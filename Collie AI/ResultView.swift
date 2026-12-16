//
//  ResultView.swift
//  Collie_V2
//
//  PRIVACY COMPLIANCE: Apple App Store Review Guidelines 5.1.1(i) and 5.1.2(i)
//
//  sendStatsToBackend() transmits user-entered academic stats to our backend,
//  which forwards them to OpenAI. This must NEVER be called unless the user
//  has explicitly accepted the AI consent disclosure in AIConsentView.
//  The @AppStorage guard below is a secondary enforcement layer; the primary
//  gate is the fullScreenCover in Collie_V2App.
//

import SwiftUI

struct ResultView: View {
    @ObservedObject var appData: AppData

    // MARK: - Privacy guard (Apple 5.1.1(i) / 5.1.2(i))
    // Secondary enforcement: prevents AI network call if consent flag is missing.
    @AppStorage("hasAcceptedAIConsent") private var hasAcceptedAIConsent = false

    @State private var isLoading = true
    @State private var showContent = false
    @State private var failed = false

    var body: some View {
        VStack(spacing: 30) {
            if isLoading {
                ProgressView("Analyzing...")
                    .progressViewStyle(CircularProgressViewStyle(tint: .blue))
                    .scaleEffect(1.5)
                    .onAppear {
                        checkStats()
                    }
            } else if showContent {
                VStack(spacing: 24) {
                    Image(systemName: failed ? "exclamationmark.triangle.fill" : "checkmark.seal.fill")
                        .font(.system(size: 64))
                        .foregroundColor(failed ? .orange : .green)
                        .transition(.scale)
                    
                    Text(failed ? "Couldn't Check Your Stats" : "Analysis Complete")
                        .font(.largeTitle)
                        .bold()
                        .multilineTextAlignment(.center)
                        .foregroundColor(.primary)
                    
                    Text(appData.resultMessage ?? "No message received.")
                        .font(.body)
                        .multilineTextAlignment(.center)
                        .foregroundColor(.secondary)
                        .lineSpacing(6)
                        .padding(.horizontal)

                    if failed {
                        Button("Try Again") {
                            showContent = false
                            isLoading = true
                        }
                        .font(.headline)
                    }
                    Button(action: {
                        NotificationCenter.default.post(name: .goToComparisonSummary, object: nil)
                    }) {
                        Text("View Full Summary")
                            .font(.headline)
                            .frame(maxWidth: .infinity)
                            .padding()
                            .background(
                                LinearGradient(gradient: Gradient(colors: [Color.blue.opacity(0.8), Color.blue]), startPoint: .leading, endPoint: .trailing)
                            )
                            .foregroundColor(.white)
                            .cornerRadius(14)
                            .shadow(color: Color.blue.opacity(0.4), radius: 6, x: 0, y: 4)
                    }
                    .padding(.horizontal, 20)
                    .transition(.opacity)
                }
                .padding()
                .background(Color(UIColor.systemBackground).opacity(0.95))
                .cornerRadius(20)
                .shadow(color: Color.black.opacity(0.1), radius: 15, x: 0, y: 5)
                .padding(.horizontal, 20)
            }
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .padding()
    }

    // PRIVACY GUARD: Only transmit user data to the backend after the user has
    // explicitly granted consent (Apple Review Guidelines 5.1.1(i) and 5.1.2(i)).
    private func checkStats() {
        guard hasAcceptedAIConsent else {
            appData.resultMessage = "AI features require consent. Please restart the app."
            failed = true
            isLoading = false
            showContent = true
            return
        }
        sendStatsToBackend(college: appData.selectedUniversity ?? "", userStats: appData.userStats) { result in
            switch result {
            case .success(let message):
                appData.resultMessage = message
                failed = false
            case .failure(let error) where error.code == "not_found":
                // Not a failure for the student: the full report still works without school numbers.
                appData.resultMessage = "We don't have published admissions numbers for this college, so your report will focus on your own profile."
                failed = false
            case .failure(let error):
                appData.resultMessage = error.displayMessage
                failed = true
            }
            withAnimation(.easeIn(duration: 0.6)) {
                isLoading = false
                showContent = true
            }
        }
    }
}
