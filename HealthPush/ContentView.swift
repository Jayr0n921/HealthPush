import SwiftUI

struct ContentView: View {
    @EnvironmentObject var m: HealthManager
    @State private var text: String = ""

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            Text("健康推送").font(.title2).bold()

            TextField("推送地址 https://...", text: $text)
                .textFieldStyle(RoundedBorderTextFieldStyle())
                .autocapitalization(.none)
                .disableAutocorrection(true)

            HStack {
                Button("保存并测试") {
                    m.endpoint = text.trimmingCharacters(in: .whitespacesAndNewlines)
                    UserDefaults.standard.set(m.endpoint, forKey: "endpoint")
                    m.pushNow()
                }.buttonStyle(.borderedProminent)

                Button("重新授权") { m.start() }.buttonStyle(.bordered)
            }

            Text(m.status).font(.subheadline)

            ScrollView {
                Text(m.log).font(.footnote).frame(maxWidth: .infinity, alignment: .leading)
            }
            Spacer()
        }
        .padding()
        .onAppear { text = m.endpoint }
    }
}
