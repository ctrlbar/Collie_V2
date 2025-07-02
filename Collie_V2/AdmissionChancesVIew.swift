import SwiftUI
import StoreKit

struct AdmissionChancesView: View {
    @ObservedObject var appData: AppData
    @Binding var currentPage: Int

    @State private var isLoading = true
    @State private var gptLoading = false
    @State private var gptError: String?
    @State private var alertText: String?
    @State private var showingAlert = false
    @State private var overallScore: Double = 0
    @State private var categoryRatings: [CategoryRating] = []
    @State private var overallExplanation: String?
    @State private var animateIn = false

    var cleanedCollegeName: String {
        if let name = appData.selectedUniversity {
            return name.components(separatedBy: " (").first ?? name
        }
        return "N/A"
    }

    func colorForScore(_ score: Double) -> Color {
        let normalized = score / 100
        return Color(red: 1 - normalized, green: normalized, blue: 0)
    }
    
    var body: some View {
        VStack(spacing: 16) {
            // Header
            VStack(alignment: .leading, spacing: 4) {
                Text("Admission Summary")
                    .font(.largeTitle)
                    .bold()
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            .padding(.horizontal)

            if isLoading {
                VStack {
                    Spacer()
                    ProgressView("Calculating admission chances...")
                        .padding()
                    Spacer()
                }
                .frame(maxWidth: .infinity, maxHeight: .infinity)
            } else if let error = gptError {
                Text("Error: \(error)")
                    .foregroundColor(.red)
                    .multilineTextAlignment(.center)
                    .padding()
            } else {
                ScrollView {
                    VStack(spacing: 24) {
                        // Overall Score
                        VStack(alignment: .leading, spacing: 12) {
                            HStack(spacing: 8) {
                                Image(systemName: "graduationcap.fill")
                                    .foregroundColor(.white)
                                    .padding(6)
                                    .background(Color.blue)
                                    .clipShape(Circle())

                                Text("Target College: \(cleanedCollegeName)")
                                    .font(.title3)
                                    .foregroundColor(.blue)
                            }

                            HStack {
                                Spacer()
                                Text("\(Int(overallScore))/100")
                                    .font(.title3)
                                    .bold()
                                    .foregroundColor(colorForScore(overallScore))
                            }

                            ProgressView(value: overallScore, total: 100)
                                .progressViewStyle(LinearProgressViewStyle(tint: colorForScore(overallScore)))
                                .frame(height: 20)
                                .cornerRadius(10)

                            if let explanation = overallExplanation {
                                Text(explanation)
                                    .font(.body)
                                    .multilineTextAlignment(.leading)
                                    .padding(.top, 4)
                            }
                        }
                        .padding()
                        .background(Color(.systemGray6))
                        .cornerRadius(12)
                        .shadow(radius: 3)
                        .padding(.horizontal)

                        // Category Ratings
                        VStack(alignment: .leading, spacing: 16) {
                            Text("Category Breakdown")
                                .font(.title3)
                                .bold()
                                .padding(.bottom, 4)

                            ForEach(categoryRatings) { category in
                                VStack(alignment: .leading) {
                                    HStack {
                                        Text(category.title).bold()
                                        Spacer()
                                        Text("\(Int(category.score)) / 100")
                                            .foregroundColor(colorForScore(category.score))
                                        Button(action: {
                                            alertText = category.explanation
                                            showingAlert = true
                                        }) {
                                            Image(systemName: "info.circle")
                                                .foregroundColor(.blue)
                                        }
                                    }

                                    ProgressView(value: category.score, total: 100)
                                        .progressViewStyle(LinearProgressViewStyle(tint: colorForScore(category.score)))
                                        .frame(height: 12)
                                        .cornerRadius(6)
                                }
                            }
                        }
                        .padding()
                        .background(Color(.systemGray6))
                        .cornerRadius(12)
                        .shadow(radius: 3)
                        .padding(.horizontal)
                    }
                    .padding(.top)
                }
            }

            Spacer()

            // ✅ Always show bottom buttons in this view
            HStack(spacing: 12) {
                Button(action: {
                    withAnimation {
                        currentPage = 0 // Back to WelcomeView
                    }
                }) {
                    HStack(spacing: 8) {
                        Image(systemName: "house")
                        Text("Home").bold()
                    }
                    .font(.headline)                   // uniform font
                    .frame(maxWidth: .infinity, minHeight: 44)  // fixed min height
                    .padding(.vertical, 8)             // uniform vertical padding
                    .background(Color.gray.opacity(0.2))
                    .foregroundColor(Color.primary)
                    .cornerRadius(10)
                    .contentShape(Rectangle())         // better tappable area
                }

                Button(action: {
                    withAnimation {
                        currentPage = 7 // Go to GPTChatView
                    }
                }) {
                    HStack(spacing: 8) {
                        Image(systemName: "message.fill")
                        Text("Ask Collie for Advice").bold()
                    }
                    .font(.headline)                   // uniform font
                    .frame(maxWidth: .infinity, minHeight: 44)  // fixed min height
                    .padding(.vertical, 8)             // uniform vertical padding
                    .background(Color.blue)
                    .foregroundColor(.white)
                    .cornerRadius(10)
                    .contentShape(Rectangle())
                }
            }
            .padding(.horizontal)


        }
        .opacity(animateIn ? 1 : 0)
        .offset(y: animateIn ? 0 : 20)
        .animation(.easeOut(duration: 0.5), value: animateIn)
        .padding(.bottom)
        .alert(isPresented: $showingAlert) {
            Alert(title: Text("Explanation"), message: Text(alertText ?? ""), dismissButton: .default(Text("OK")))
        }

        .onAppear {
            animateIn = true
            generateGPTRatings()
        }
    }

    func generateGPTRatings() {
        guard let college = appData.selectedUniversity else {
            gptError = "No university selected."
            isLoading = false
            return
        }

        gptLoading = true
        gptError = nil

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
                gptLoading = false
                isLoading = false
                switch result {
                case .success(let summaryResult):
                    self.categoryRatings = summaryResult.categoryRatings
                    self.overallScore = summaryResult.overallScore
                    self.overallExplanation = summaryResult.overallExplanation
                case .failure(let error):
                    self.gptError = "GPT Error: \(error.localizedDescription)"
                }
                if !appData.hasRated {
                    appData.hasRated = true
                    if let windowScene = UIApplication.shared.connectedScenes
                        .first(where: { $0.activationState == .foregroundActive }) as? UIWindowScene {
                        AppStore.requestReview(in: windowScene)
                    }
                }

            }
        }
    }
}
