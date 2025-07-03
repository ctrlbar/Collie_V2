//
//  ResultView.swift
//  Collie_V2
//
//  Created by user on 7/3/25.
//

import SwiftUI

struct ResultView: View {
    @ObservedObject var appData: AppData
    @State private var isLoading = true
    @State private var showContent = false

    var body: some View {
        VStack(spacing: 30) {
            if isLoading {
                ProgressView("Analyzing...")
                    .progressViewStyle(CircularProgressViewStyle(tint: .blue))
                    .scaleEffect(1.5)
                    .onAppear {
                        sendStatsToBackend(college: appData.selectedUniversity ?? "", userStats: appData.userStats) { response in
                            DispatchQueue.main.asyncAfter(deadline: .now() + 0.5) {
                                appData.resultMessage = response
                                withAnimation(.easeIn(duration: 0.6)) {
                                    isLoading = false
                                    showContent = true
                                }
                            }
                        }
                    }
            } else if showContent {
                VStack(spacing: 24) {
                    Image(systemName: "checkmark.seal.fill")
                        .font(.system(size: 64))
                        .foregroundColor(.green)
                        .transition(.scale)
                    
                    Text("Analysis Complete")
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
}
