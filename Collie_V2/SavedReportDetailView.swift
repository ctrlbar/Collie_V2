//
//  SavedReportDetailView.swift
//  Collie_V2
//
//  Created by user on 7/3/25.
//

import SwiftUI

struct SavedReportDetailView: View {
    @ObservedObject var appData: AppData
    @Binding var currentPage: Int

    var report: SavedReport {
        appData.currentSavedReport!
    }

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                Text(report.university)
                    .font(.largeTitle)
                    .bold()

                Text("Major: \(report.major)")
                    .font(.title3)
                    .foregroundColor(.secondary)

                Text("Saved on \(report.timestamp.formatted(date: .long, time: .shortened))")
                    .font(.caption)
                    .foregroundColor(.gray)

                Divider()

                Text("Overall Admission Chance")
                    .font(.headline)
                Text(String(format: "%.1f%%", report.overallScore))
                    .font(.title)
                    .bold()

                Text(report.overallExplanation)
                    .font(.body)
                    .padding(.bottom)

                ForEach(report.categoryRatings) { rating in
                    VStack(alignment: .leading, spacing: 4) {
                        Text(rating.title)
                            .font(.headline)
                        Text(String(format: "%.1f%%", rating.score))
                            .font(.subheadline)
                            .bold()
                        Text(rating.explanation)
                            .font(.body)
                    }
                    .padding()
                    .background(Color.gray.opacity(0.1))
                    .cornerRadius(8)
                }

                Spacer()
            }
            .padding()
        }
        .navigationTitle("Report Details")
        .toolbar {
            ToolbarItem(placement: .navigationBarLeading) {
                Button("Back") {
                    currentPage = 9
                }
            }
        }
    }
}

