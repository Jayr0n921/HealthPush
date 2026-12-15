import SwiftUI

@main
struct HealthPushApp: App {
    @StateObject private var manager = HealthManager()

    var body: some Scene {
        WindowGroup {
            ContentView()
                .environmentObject(manager)
        }
    }
}
