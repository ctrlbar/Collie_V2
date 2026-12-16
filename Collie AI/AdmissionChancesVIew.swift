import SwiftUI
import StoreKit

// MARK: - Privacy Compliance
// Apple App Store Review Guidelines 5.1.1(i) and 5.1.2(i)
//
// generateGPTRatings() calls fetchRealGPTSummary(), which transmits the user's
// full academic profile (GPA, test scores, extracurriculars, college, major)
// to our backend and on to OpenAI. This must NEVER execute unless the user
// has explicitly accepted the AI Data Processing & Privacy consent screen.
// The @AppStorage guard below is a secondary enforcement layer; the primary
// gate is the fullScreenCover in Collie_V2App.

struct AdmissionChancesView: View {
    @ObservedObject var appData: AppData
    @Binding var currentPage: Int

    // MARK: - Privacy guard (Apple 5.1.1(i) / 5.1.2(i))
    // Secondary enforcement: prevents AI call if consent flag is missing.
    @AppStorage("hasAcceptedAIConsent") private var hasAcceptedAIConsent = false

    @State private var showingSaveAlert = false
    @State private var isLoading = true
    @State private var gptLoading = false
    @State private var gptError: String?
    @State private var gptErrorIsRetryable = false
    @State private var alertText: String?
    @State private var showingAlert = false
    @State private var showingWhichAlert: AlertType = .none
    @State private var overallScore: Double = 0
    @State private var categoryRatings: [CategoryRating] = []
    @State private var overallExplanation: String?
    @State private var animateIn = false
    @State private var summaryResult: GPTSummaryResponse? = nil

    enum AlertType {
        case none
        case explanation
        case savedReport
    }
    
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
        VStack(spacing: 12) {
            headerView
            contentView
            Spacer()
            bottomButtons
        }
        .opacity(animateIn ? 1 : 0)
        .offset(y: animateIn ? 0 : 20)
        .animation(.easeOut(duration: 0.5), value: animateIn)
        .padding(.bottom)
        .alert(isPresented: Binding<Bool>(
            get: { showingWhichAlert != .none },
            set: { newValue in
                if !newValue {
                    showingWhichAlert = .none
                }
            }
        )) {
            switch showingWhichAlert {
            case .explanation:
                return Alert(
                    title: Text("Explanation"),
                    message: Text(alertText ?? ""),
                    dismissButton: .default(Text("OK")) {
                        showingWhichAlert = .none
                    }
                )
            case .savedReport:
                return Alert(
                    title: Text("Report Saved"),
                    message: Text("Your admission report was saved successfully."),
                    dismissButton: .default(Text("OK")) {
                        showingWhichAlert = .none
                    }
                )
            case .none:
                return Alert(title: Text(""), message: Text(""), dismissButton: .default(Text("OK")))
            }
        }
        .onAppear {
            animateIn = true
            generateGPTRatings()
        }
    }
    
    private var headerView: some View {
        VStack(alignment: .leading, spacing: 4) {
            Text("Admission Summary")
                .font(.title2)
                .bold()
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(.horizontal, 12)
    }
    
    @ViewBuilder
    private var contentView: some View {
        if isLoading {
            loadingView
        } else if let error = gptError {
            errorView(error)
        } else {
            mainScrollView
        }
    }
    
    private var loadingView: some View {
        VStack(spacing: 20) {
            Spacer()

            Image(systemName: "book.closed")
                .resizable()
                .scaledToFit()
                .frame(width: 80, height: 80)
                .foregroundColor(.blue.opacity(0.8))

            Text("Retrieving your analysis...")
                .font(.title3)
                .fontWeight(.semibold)
                .multilineTextAlignment(.center)
                .padding(.horizontal)

            ProgressView()
                .scaleEffect(1.5)
                .progressViewStyle(CircularProgressViewStyle(tint: .blue))

            Text("Please wait while we process your results.")
                .font(.footnote)
                .foregroundColor(.gray)
                .multilineTextAlignment(.center)
                .padding(.horizontal, 32)

            Spacer()
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
    }

    
    private func errorView(_ error: String) -> some View {
        VStack(spacing: 16) {
            Image(systemName: "exclamationmark.triangle.fill")
                .font(.system(size: 44))
                .foregroundColor(.orange)
            Text("We couldn't finish your report")
                .font(.title3)
                .fontWeight(.semibold)
            Text(error)
                .foregroundColor(.secondary)
                .multilineTextAlignment(.center)
            if gptErrorIsRetryable {
                Button("Try Again") {
                    isLoading = true
                    generateGPTRatings()
                }
                .font(.headline)
                .padding(.top, 4)
            }
        }
        .padding()
        .frame(maxWidth: .infinity, maxHeight: .infinity)
    }
    
    private var mainScrollView: some View {
        ScrollView {
            VStack(spacing: 24) {
                overallScoreCard
                categoryRatingsView
                saveReportButton
            }
            .padding(.top)
        }
    }
    
    private var overallScoreCard: some View {
        VStack(alignment: .leading, spacing: 8) {
            HStack(spacing: 8) {
                Image(systemName: "graduationcap.fill")
                    .foregroundColor(.white)
                    .padding(6)
                    .background(Color.blue)
                    .clipShape(Circle())
                
                Text("Target College: \(cleanedCollegeName)")
                    .font(.headline)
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
        .padding(12)
        .background(Color(.systemGray6))
        .cornerRadius(12)
        .shadow(radius: 3)
        .padding(.horizontal, 12)
    }
    
    private var categoryRatingsView: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text("Category Breakdown")
                .font(.headline)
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
                            showingWhichAlert = .explanation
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
        .padding(12)
        .background(Color(.systemGray6))
        .cornerRadius(12)
        .shadow(radius: 3)
        .padding(.horizontal, 12)
    }
    
    private var saveReportButton: some View {
        Button(action: {
            guard let college = appData.selectedUniversity else { return }
            if let summaryResult = self.summaryResult {
                appData.saveReport(
                    university: cleanedCollegeName,
                    major: appData.selectedMajor ?? "N/A",
                    summary: summaryResult
                )
                showingWhichAlert = .savedReport
            } else {
                alertText = "No report to save yet."
                showingWhichAlert = .explanation
            }
        }) {
            Text("Save Report")
                .font(.headline)
                .frame(maxWidth: .infinity)
                .padding()
                .background(Color.green)
                .foregroundColor(.white)
                .cornerRadius(12)
                .padding(.horizontal, 12)
        }
    }
    
    private var bottomButtons: some View {
        HStack(spacing: 12) {
            Button(action: {
                withAnimation {
                    currentPage = 0
                }
            }) {
                HStack(spacing: 8) {
                    Image(systemName: "house")
                    Text("Home").bold()
                }
                .font(.headline)
                .frame(maxWidth: .infinity, minHeight: 44)
                .padding(.vertical, 8)
                .background(Color.gray.opacity(0.2))
                .foregroundColor(Color.primary)
                .cornerRadius(10)
                .contentShape(Rectangle())
            }

            Button(action: {
                withAnimation {
                    currentPage = 7
                }
            }) {
                HStack(spacing: 8) {
                    Image(systemName: "message.fill")
                    Text("Ask Collie for Advice").bold()
                }
                .font(.headline)
                .frame(maxWidth: .infinity, minHeight: 44)
                .padding(.vertical, 8)
                .background(Color.blue)
                .foregroundColor(.white)
                .cornerRadius(10)
                .contentShape(Rectangle())
            }
        }
        .padding(.horizontal, 12)
        .padding(.bottom, 8)
    }
    
    func generateGPTRatings() {
        guard let college = appData.selectedUniversity else {
            gptError = "No university selected."
            isLoading = false
            return
        }

        // PRIVACY GUARD: Do not transmit user data to OpenAI without explicit consent.
        // This satisfies Apple Review Guidelines 5.1.1(i) and 5.1.2(i).
        guard hasAcceptedAIConsent else {
            gptError = "AI features require your consent. Please restart the app."
            isLoading = false
            return
        }

        gptLoading = true
        gptError = nil

        fetchRealGPTSummary(
            college: college,
            collegeIDs: appData.collegeIDs,
            userStats: appData.userStats,
            extracurriculars: appData.extracurriculars,
            honors: appData.honors,
            clubs: appData.clubs,
            major: appData.selectedMajor ?? "N/A"
        ) { result in
            gptLoading = false
            isLoading = false
            switch result {
            case .success(let summaryResult):
                self.summaryResult = summaryResult
                self.categoryRatings = summaryResult.categoryRatings
                self.overallScore = summaryResult.overallScore
                self.overallExplanation = summaryResult.overallExplanation
                // Ask for a rating only after a report worked, never after an error.
                if !appData.hasRated {
                    appData.hasRated = true
                    if let windowScene = UIApplication.shared.connectedScenes
                        .first(where: { $0.activationState == .foregroundActive }) as? UIWindowScene {
                        AppStore.requestReview(in: windowScene)
                    }
                }
            case .failure(let error):
                self.gptError = error.displayMessage
                self.gptErrorIsRetryable = error.isRetryable
            }
        }
    }
}
