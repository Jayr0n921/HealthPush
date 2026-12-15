import Foundation
import HealthKit

final class HealthManager: ObservableObject {
    let store = HKHealthStore()

    @Published var status: String = "还没开始"
    @Published var endpoint: String = UserDefaults.standard.string(forKey: "endpoint") ?? "https://ntfy.sh/dafeiyu-health-43599437"
    @Published var log: String = ""

    private let watch: [HKQuantityTypeIdentifier] = [
        .heartRate, .restingHeartRate, .heartRateVariabilitySDNN,
        .stepCount, .activeEnergyBurned, .basalEnergyBurned,
        .bodyMass, .oxygenSaturation, .distanceWalkingRunning, .appleExerciseTime
    ]

    private var observers: [HKObserverQuery] = []

    func start() {
        guard HKHealthStore.isHealthDataAvailable() else {
            status = "这台设备不支持健康数据"
            return
        }
        var read = Set<HKObjectType>()
        for id in watch {
            if let t = HKObjectType.quantityType(forIdentifier: id) { read.insert(t) }
        }
        if let sleep = HKObjectType.categoryType(forIdentifier: .sleepAnalysis) { read.insert(sleep) }
        if let workout = HKObjectType.workoutType() as HKObjectType? { read.insert(workout) }

        store.requestAuthorization(toShare: [], read: read) { [weak self] ok, err in
            DispatchQueue.main.async {
                self?.status = ok ? "已授权" : "授权失败：\(err?.localizedDescription ?? "未知")"
            }
            guard ok, let self = self else { return }
            self.setupObservers()
            self.pushNow()
        }
    }

    private func setupObservers() {
        for id in watch {
            guard let t = HKObjectType.quantityType(forIdentifier: id) else { continue }
            let q = HKObserverQuery(sampleType: t, predicate: nil) { [weak self] _, completion, _ in
                self?.pushNow()
                completion()
            }
            observers.append(q)
            store.execute(q)
            store.enableBackgroundDelivery(for: t, frequency: .immediate) { _, _ in }
        }
        if let sleep = HKObjectType.categoryType(forIdentifier: .sleepAnalysis) {
            let q = HKObserverQuery(sampleType: sleep, predicate: nil) { [weak self] _, completion, _ in
                self?.pushNow()
                completion()
            }
            observers.append(q)
            store.execute(q)
            store.enableBackgroundDelivery(for: sleep, frequency: .hourly) { _, _ in }
        }
    }

    func pushNow() {
        let ep = endpoint.trimmingCharacters(in: .whitespacesAndNewlines)
        guard let url = URL(string: ep), !ep.isEmpty else {
            setLog("没有推送地址")
            return
        }
        collect { payload in
            guard JSONSerialization.isValidJSONObject(payload),
                  let body = try? JSONSerialization.data(withJSONObject: payload) else { return }
            var req = URLRequest(url: url)
            req.httpMethod = "POST"
            req.setValue("application/json", forHTTPHeaderField: "Content-Type")
            req.httpBody = body
            URLSession.shared.dataTask(with: req) { _, resp, err in
                DispatchQueue.main.async {
                    if let err = err { self.setLog("推送失败：\(err.localizedDescription)") }
                    else if let h = resp as? HTTPURLResponse { self.setLog("已推 \(body.count) 字节，HTTP \(h.statusCode)") }
                    else { self.setLog("已推 \(body.count) 字节") }
                }
            }.resume()
        }
    }

    private func setLog(_ s: String) {
        let f = DateFormatter()
        f.dateFormat = "HH:mm:ss"
        log = "\(f.string(from: Date())) \(s)\n" + log
    }

    private func collect(_ done: @escaping ([String: Any]) -> Void) {
        var out: [String: Any] = [:]
        let now = Date()
        let cal = Calendar.current
        let start = cal.startOfDay(for: now)

        let group = DispatchGroup()

        func latest(_ id: HKQuantityTypeIdentifier, _ unit: HKUnit, _ scale: Double, _ key: String) {
            guard let t = HKObjectType.quantityType(forIdentifier: id) else { return }
            let s = HKSampleQuery(sampleType: t, predicate: nil, limit: 1,
                                  sortDescriptors: [NSSortDescriptor(key: HKSampleSortIdentifierEndDate, ascending: false)]) { _, samples, _ in
                if let q = samples?.first as? HKQuantitySample {
                    out[key] = q.quantity.doubleValue(for: unit) * scale
                    out[key + "_t"] = Int(q.endDate.timeIntervalSince1970)
                }
                group.leave()
            }
            group.enter()
            store.execute(s)
        }

        func todaySum(_ id: HKQuantityTypeIdentifier, _ unit: HKUnit, _ scale: Double, _ key: String) {
            guard let t = HKObjectType.quantityType(forIdentifier: id) else { return }
            let p = HKQuery.predicateForSamples(withStart: start, end: now, options: .strictStartDate)
            let s = HKStatisticsQuery(quantityType: t, quantitySamplePredicate: p, options: .cumulativeSum) { _, st, _ in
                if let v = st?.sumQuantity()?.doubleValue(for: unit) { out[key] = v * scale }
                group.leave()
            }
            group.enter()
            store.execute(s)
        }

        latest(.heartRate, HKUnit.count().unitDivided(by: .minute()), 1, "hr")
        latest(.restingHeartRate, HKUnit.count().unitDivided(by: .minute()), 1, "rhr")
        latest(.heartRateVariabilitySDNN, HKUnit.secondUnit(with: .milli), 1, "hrv")
        latest(.bodyMass, HKUnit.gramUnit(with: .kilo), 1, "weight")
        latest(.oxygenSaturation, HKUnit.percent(), 100, "spo2")
        todaySum(.stepCount, .count(), 1, "steps")
        todaySum(.activeEnergyBurned, .kilocalorie(), 1, "active_kcal")
        todaySum(.basalEnergyBurned, .kilocalorie(), 1, "basal_kcal")
        todaySum(.distanceWalkingRunning, HKUnit.meterUnit(with: .kilo), 1, "distance_km")
        todaySum(.appleExerciseTime, .minute(), 1, "exercise_min")

        // 昨晚睡眠：近 24 小时的睡眠样本，把非卧床的时长加起来
        if let sleep = HKObjectType.categoryType(forIdentifier: .sleepAnalysis) {
            let p = HKQuery.predicateForSamples(withStart: now.addingTimeInterval(-86400), end: now, options: [])
            let s = HKSampleQuery(sampleType: sleep, predicate: p, limit: HKObjectQueryNoLimit,
                                  sortDescriptors: [NSSortDescriptor(key: HKSampleSortIdentifierEndDate, ascending: false)]) { _, samples, _ in
                var sec = 0.0
                for sm in samples as? [HKCategorySample] ?? [] {
                    if #available(iOS 16.0, *), sm.value == HKCategoryValueSleepAnalysis.inBed.rawValue { continue }
                    if sm.value == 0 { continue }
                    sec += sm.endDate.timeIntervalSince(sm.startDate)
                }
                if sec > 0 { out["sleep_h"] = (sec / 3600 * 10).rounded() / 10 }
                group.leave()
            }
            group.enter()
            store.execute(s)
        }

        group.notify(queue: .main) {
            let f = ISO8601DateFormatter()
            out["ts"] = f.string(from: now)
            out["device"] = "HealthPush"
            done(out)
        }
    }
}
