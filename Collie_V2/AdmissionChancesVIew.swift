import SwiftUI

struct AdmissionChancesView: View {
    @ObservedObject var appData: AppData
    @Binding var currentPage: Int

    @State private var categoryRatings: [CategoryRating] = []
    @State private var overallChance: Double = 0

    @State private var isLoading = true
    @State private var gptError: String?
    @State private var alertText: String?
    @State private var showingAlert = false

    var body: some View {
        VStack(spacing: 30) {
            if isLoading {
                ProgressView("Calculating admission chances...")
            } else if let error = gptError {
                Text("Error: \(error)").foregroundColor(.red)
            } else {
                // Overall Chance
                VStack {
                    Text("Overall Admission Chances")
                        .font(.headline)
                    HStack {
                        ProgressView(value: overallChance, total: 100)
                            .progressViewStyle(LinearProgressViewStyle(tint: colorForScore(overallChance)))
                            .frame(height: 12)
                            .cornerRadius(6)
                        Text("\(Int(overallChance))%")
                            .bold()
                            .foregroundColor(colorForScore(overallChance))
                            .frame(width: 50)
                    }
                }

                // Categories
                ForEach(categoryRatings) { category in
                    categoryBar(title: category.title, value: category.score, infoText: category.explanation)
                }

                Spacer()
            }
        }
        .padding()
        .onAppear(perform: generateGPTRatings)
        .alert(isPresented: $showingAlert) {
            Alert(title: Text("Explanation"), message: Text(alertText ?? ""), dismissButton: .default(Text("OK")))
        }
    }

    func categoryBar(title: String, value: Double, infoText: String) -> some View {
        VStack(alignment: .leading) {
            HStack {
                Text(title).bold()
                Button(action: {
                    alertText = infoText
                    showingAlert = true
                }) {
                    Image(systemName: "info.circle").foregroundColor(.blue)
                }
                Spacer()
                Text("\(Int(value))/100")
                    .font(.caption)
                    .foregroundColor(colorForScore(value))
            }
            ProgressView(value: value, total: 100)
                .progressViewStyle(LinearProgressViewStyle(tint: colorForScore(value)))
                .frame(height: 12)
                .cornerRadius(6)
        }
    }

    func colorForScore(_ score: Double) -> Color {
        let normalized = score / 100
        return Color(red: 1 - normalized, green: normalized, blue: 0)
    }

    func generateGPTRatings() {
        guard let college = appData.selectedUniversity else {
            gptError = "No university selected."
            isLoading = false
            return
        }

        fetchRealGPTSummary(
            college: college,
            userStats: appData.userStats,
            extracurriculars: appData.extracurriculars,
            honors: appData.honors,
            clubs: appData.clubs,
            averageGPA: nil,
            admissionRate: nil,
            major: appData.selectedMajor ?? "N/A"
        ) { result in
            DispatchQueue.main.async {
                isLoading = false
                switch result {
                case .success(let ratings):
                    self.categoryRatings = ratings
                    self.overallChance = ratings.map { $0.score }.reduce(0, +) / Double(ratings.count)
                case .failure(let error):
                    self.gptError = "GPT Error: \(error.localizedDescription)"
                }
            }
        }
    }
}
