import SwiftUI

struct ResultView: View {
    @ObservedObject var appData: AppData
    @State private var isLoading = true

    var body: some View {
        VStack(spacing: 20) {
            if isLoading {
                ProgressView("Analyzing...")
                    .onAppear {
                        sendStatsToBackend(college: appData.selectedUniversity ?? "", userStats: appData.userStats) { response in
                            DispatchQueue.main.async {
                                appData.resultMessage = response
                                isLoading = false
                            }
                        }
                    }
            } else {
                VStack(spacing: 20) {
                    Text("Results")
                        .font(.title)
                        .bold()
                    Text(appData.resultMessage ?? "No message received.")
                        .font(.body)
                        .multilineTextAlignment(.center)
                        .padding()

                    Button(action: {
                        NotificationCenter.default.post(name: .goToComparisonSummary, object: nil)
                    }) {
                        Text("See Results")
                            .font(.headline)
                            .padding()
                            .frame(maxWidth: .infinity)
                            .background(Color.blue)
                            .foregroundColor(.white)
                            .cornerRadius(12)
                    }
                }
            }
        }
        .padding()
    }
}

struct WelcomeView: View {
    @Binding var currentPage: Int
    @State private var showMain = false

    var body: some View {
        VStack(spacing: 30) {
            if showMain {
                VStack(spacing: 20) {
                    Image(systemName: "book.fill")
                        .resizable()
                        .scaledToFit()
                        .frame(width: 80, height: 80)
                        .foregroundColor(.blue)

                    Text("Welcome to Collie")
                        .font(.largeTitle)
                        .bold()
                        .multilineTextAlignment(.center)
                        .foregroundColor(Color.primary)

                    Text("Your personal College Advisor")
                        .font(.body)
                        .foregroundColor(.secondary)
                        .multilineTextAlignment(.center)
                        .padding(.horizontal, 30)

                    Button(action: {
                        currentPage += 1
                    }) {
                        Text("Get Started")
                            .font(.title2)
                            .bold()
                            .padding()
                            .frame(maxWidth: 220)
                            .background(Color.blue)
                            .foregroundColor(.white)
                            .cornerRadius(15)
                            .shadow(radius: 5)
                    }

                }
                .transition(.opacity.combined(with: .scale))
            } else {
                VStack(spacing: 20) {
                    Text("👋 Hi, I'm Collie")
                        .font(.largeTitle)
                        .foregroundColor(Color.primary)

                    ProgressView()
                        .progressViewStyle(CircularProgressViewStyle(tint: .blue))
                        .scaleEffect(1.5)
                        .onAppear {
                            DispatchQueue.main.asyncAfter(deadline: .now() + 2.0) {
                                withAnimation(.easeInOut(duration: 0.5)) {
                                    showMain = true
                                }
                            }
                        }
                }
            }
        }
        .frame(maxHeight: .infinity)
        .padding()
    }
}


struct StatSelectionView: View {
    @Binding var selectedStats: Set<String>

    let statOptions = [
        ("SAT Score", "your total SAT score (out of 1600)"),
        ("ACT Score", "your composite ACT score (out of 36)"),
        ("GPA", "your cumulative unweighted GPA (out of 4.0)"),
        ("Class Rank", "your position in your graduating class"),
        ("APS", "number of APs")
    ]
    
    // Computed property to check if GPA + 1 other is selected
    var isSelectionValid: Bool {
        selectedStats.contains("GPA") && selectedStats.count >= 2
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            Text("Select Academic Stats")
                .font(.title2)
                .bold()
                .foregroundColor(Color.primary)

            ForEach(statOptions, id: \.0) { stat in
                Button(action: {
                    if selectedStats.contains(stat.0) {
                        selectedStats.remove(stat.0)
                    } else {
                        selectedStats.insert(stat.0)
                    }
                }) {
                    HStack(alignment: .top) {
                        Image(systemName: selectedStats.contains(stat.0) ? "checkmark.square" : "square")
                        VStack(alignment: .leading, spacing: 4) {
                            Text(stat.0).bold()
                            Text(stat.1)
                                .font(.caption)
                                .foregroundColor(.gray)
                        }
                    }
                    .padding()
                    .background(Color.gray.opacity(0.1))
                    .cornerRadius(8)
                }
                .buttonStyle(PlainButtonStyle())
            }
            
            if !isSelectionValid {
                Text("⚠️ Please select GPA and at least one other academic stat.")
                    .foregroundColor(.red)
                    .font(.footnote)
                    .padding(.leading, 4)
            } else {
                Text("(select at least two, including GPA)")
                    .font(.footnote)
                    .foregroundColor(.gray)
                    .padding(.leading, 4)
            }
            
            Spacer()
        }
        .padding()
    }
}


struct StatInputView: View {
    var selectedStats: Set<String>
    @Binding var userStats: [String: String]

    func isValidDecimalInput(for stat: String, value: String) -> Bool {
        if stat == "GPA" {
            if let doubleValue = Double(value) {
                return doubleValue >= 0 && doubleValue <= 5.0
            } else {
                return false
            }
        } else {
            guard let intValue = Int(value) else { return false }
            switch stat {
            case "APS": return intValue >= 0 && intValue <= 20
            case "SAT Score": return intValue >= 0 && intValue <= 1600
            case "ACT Score": return intValue >= 0 && intValue <= 36
            case "Class Rank": return intValue >= 1
            default: return true
            }
        }
    }

    var body: some View {
        Form {
            ForEach(Array(selectedStats), id: \.self) { stat in
                VStack(alignment: .leading) {
                    TextField(stat == "GPA" ? "Enter your unweighted GPA" : "Enter your \(stat)", text: Binding(
                        get: { userStats[stat, default: ""] },
                        set: { newValue in
                            if stat == "GPA" {
                                // Allow digits and one decimal point only
                                let filtered = newValue.filter { "0123456789.".contains($0) }
                                let decimalCount = filtered.filter { $0 == "." }.count
                                if filtered == newValue && decimalCount <= 1 {
                                    userStats[stat] = filtered
                                }
                            } else {
                                // Digits only for others
                                let filtered = newValue.filter { "0123456789".contains($0) }
                                if filtered == newValue {
                                    userStats[stat] = filtered
                                }
                            }
                        }
                    ))
                    .keyboardType(stat == "GPA" ? .decimalPad : .numberPad)
                    .padding(8)
                    .background(Color(UIColor.systemBackground))
                    .overlay(
                        RoundedRectangle(cornerRadius: 8)
                            .stroke(
                                (userStats[stat]?.isEmpty ?? true) || isValidDecimalInput(for: stat, value: userStats[stat] ?? "")
                                    ? Color.clear : Color.red,
                                lineWidth: 2
                            )
                    )
                }
            }
        }
    }
}

struct ExtracurricularView: View {
    @Binding var extracurriculars: String
    @Binding var honors: String
    @Binding var clubs: String

    var body: some View {
        Form {
            Section(header: Text("Extracurriculars").foregroundColor(Color.primary)) {
                TextEditor(text: $extracurriculars)
                    .frame(height: 100)
                    .foregroundColor(Color.primary)
            }
            Section(header: Text("Honors & Awards").foregroundColor(Color.primary)) {
                TextEditor(text: $honors)
                    .frame(height: 100)
                    .foregroundColor(Color.primary)
            }
            Section(header: Text("Clubs & Other").foregroundColor(Color.primary)) {
                TextEditor(text: $clubs)
                    .frame(height: 100)
                    .foregroundColor(Color.primary)
            }
        }
    }
}

struct ContentView: View {
    @StateObject private var appData = AppData()
    @State private var currentPage = 0
    @State private var isDarkMode = false

    var body: some View {
        NavigationStack {
            VStack(spacing: 10) {
                // Top bar with label and dark mode toggle
                HStack {
                    Text("Collie")
                        .font(.title)
                        .bold()
                        .foregroundColor(Color.primary)

                    Spacer()

                    Button(action: {
                        withAnimation {
                            isDarkMode.toggle()
                        }
                    }) {
                        Image(systemName: isDarkMode ? "sun.max.fill" : "moon.fill")
                            .font(.title2)
                            .foregroundColor(isDarkMode ? .yellow : .blue)
                            .padding(8)
                    }
                    .accessibilityLabel("Toggle Dark Mode")
                }
                .padding(.top, 8)
                .padding(.horizontal)

                Spacer(minLength: 10)

                Group {
                    switch currentPage {
                    case 0:
                        WelcomeView(currentPage: $currentPage)
                    case 1:
                        UniversitySelectView(appData: appData, currentPage: $currentPage)
                    case 15:
                        MajorCategorySelectionView(
                            selectedCategory: $appData.selectedCategory,
                            selectedMajor: $appData.selectedMajor
                        )
                    case 2:
                        StatSelectionView(selectedStats: $appData.selectedStats)
                    case 3:
                        StatInputView(selectedStats: appData.selectedStats, userStats: $appData.userStats)
                    case 4:
                        ExtracurricularView(extracurriculars: $appData.extracurriculars, honors: $appData.honors, clubs: $appData.clubs)
                    case 5:
                        ResultView(appData: appData)
                    case 6:
                        AdmissionChancesView(appData: appData, currentPage: $currentPage)
                    case 7:
                        GPTChatView(appData: appData, currentPage: $currentPage)
                    default:
                        Text("Done")
                            .foregroundColor(Color.primary)
                    }
                }
                .frame(maxHeight: .infinity)

                // Navigation Buttons
                if currentPage != 0 && currentPage != 5 && currentPage != 6 {
                    HStack(spacing: 12) {
                        if currentPage > 0 {
                            Button(action: { withAnimation { currentPage -= 1 } }) {
                                HStack {
                                    Image(systemName: "arrow.left")
                                    Text("Back").bold()
                                }
                                .padding()
                                .frame(maxWidth: .infinity)
                                .background(Color.gray.opacity(0.2))
                                .foregroundColor(Color.primary)
                                .cornerRadius(10)
                            }
                        }
                        if (currentPage == 1 && appData.selectedUniversity != nil) ||
                            (currentPage == 1_5 && appData.selectedCategory != nil) ||
                            (currentPage == 2 && appData.selectedStats.contains("GPA") && appData.selectedStats.count >= 2) ||
                            (currentPage == 3 && appData.statsInputAreValid) ||
                            (currentPage == 4 && appData.hasEnteredExtracurriculars) {
                            Button(action: {
                                withAnimation {
                                    if currentPage == 1 && appData.selectedUniversity != nil {
                                        currentPage = 1_5  // go to major category selection
                                    } else if currentPage == 1_5 && appData.selectedCategory != nil {
                                        currentPage = 2   // next page after category
                                    } else {
                                        currentPage += 1
                                    }
                                }
                            }) {
                                HStack {
                                    Text("Next").bold()
                                    Image(systemName: "arrow.right")
                                }
                                .padding()
                                .frame(maxWidth: .infinity)
                                .background(
                                    (currentPage == 3 && !appData.statsInputAreValid) ? Color.gray : Color.blue
                                )
                                .foregroundColor(.white)
                                .cornerRadius(10)
                            }
                            .disabled(
                                (currentPage == 4 && !appData.hasEnteredExtracurriculars) ||
                                (currentPage == 3 && !appData.statsInputAreValid)
                            )
                        }
                    }
                    .padding(.horizontal)
                }
            }
            .padding()
            .preferredColorScheme(isDarkMode ? .dark : .light)
            .onReceive(NotificationCenter.default.publisher(for: .goToComparisonSummary)) { _ in
                withAnimation {
                    currentPage = 6
                }
            }
        }
        .environmentObject(appData)
    }
}

// MARK: - Notification Extension (must be outside all structs)

extension Notification.Name {
    static let goToComparisonSummary = Notification.Name("goToComparisonSummary")
}
