import SwiftUI

struct UniversitySelectView: View {
    @ObservedObject var appData: AppData
    @Binding var currentPage: Int

    @State private var searchText = ""

    var filteredColleges: [String] {
        if searchText.isEmpty {
            return appData.allColleges
        } else {
            return appData.allColleges.filter { $0.localizedCaseInsensitiveContains(searchText) }
        }
    }

    // Helper function to remove parentheses and contents
    func collegeNameWithoutParentheses(from fullName: String) -> String {
        return fullName.components(separatedBy: " (").first ?? fullName
    }

    var body: some View {
        VStack(spacing: 16) {
            Text("Select Your Target University")
                .font(.title2)
                .bold()

            // Search bar below top bar
            TextField("Search for a university", text: $searchText)
                .padding(12)
                .background(Color(.systemGray6))
                .cornerRadius(10)
                .padding(.horizontal)

            if let error = appData.collegesError, appData.allColleges.isEmpty {
                VStack(spacing: 12) {
                    Text(error)
                        .foregroundColor(.secondary)
                        .multilineTextAlignment(.center)
                    Button("Try Again") { appData.fetchAllColleges() }
                        .font(.headline)
                }
                .padding()
            } else if appData.isLoadingColleges && appData.allColleges.isEmpty {
                ProgressView("Loading colleges...")
                    .padding()
            }

            // College list
            List(filteredColleges, id: \.self) { college in
                HStack {
                    Text(collegeNameWithoutParentheses(from: college).capitalized)
                    Spacer()
                    if appData.selectedUniversity == college {
                        Image(systemName: "checkmark.circle.fill")
                            .foregroundColor(.blue)
                    }
                }
                .contentShape(Rectangle())
                .onTapGesture {
                    appData.selectedUniversity = college

                }
            }
            .listStyle(.plain)
        }
        .padding(.top, 8)
        .onAppear {
            if appData.allColleges.isEmpty {
                appData.fetchAllColleges()
            }
        }
    }
}
