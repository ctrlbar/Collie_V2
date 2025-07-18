import SwiftUI

struct SavedReportsListView: View {
    @ObservedObject var appData: AppData
    @Binding var currentPage: Int

    var body: some View {
        VStack(spacing: 0) {
            // Title bar
            Text("Saved Reports")
                .font(.title2)
                .bold()
                .frame(maxWidth: .infinity, alignment: .leading)
                .padding([.leading, .top, .bottom], 16)

            if appData.savedReports.isEmpty {
                Spacer()
                Text("No saved reports yet.")
                    .foregroundColor(.secondary)
                    .padding()
                Spacer()
            } else {
                List {
                    ForEach(appData.savedReports.sorted(by: { $0.timestamp > $1.timestamp })) { report in
                        Button(action: {
                            appData.selectedUniversity = report.university
                            appData.selectedMajor = report.major
                            currentPage = 10
                            appData.currentSavedReport = report
                        }) {
                            VStack(alignment: .leading, spacing: 6) {
                                Text(report.university)
                                    .font(.headline)
                                Text("Major: \(report.major)")
                                    .font(.subheadline)
                                Text("Saved on: \(report.timestamp.formatted(date: .abbreviated, time: .shortened))")
                                    .font(.caption)
                                    .foregroundColor(.gray)
                            }
                            .padding(8)
                        }
                    }
                    .onDelete { indexSet in
                        appData.savedReports.remove(atOffsets: indexSet)
                        appData.saveReportsToUserDefaults()
                    }
                }
                .listStyle(.plain)
            }

            // Bottom-aligned Home Button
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
            .padding([.horizontal, .top, .bottom], 16)
        }
    }
}
