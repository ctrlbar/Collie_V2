import SwiftUI

struct CollieLogoView: View {
    var size: CGFloat = 70
    
    var body: some View {
        Image("collielogov2")
            .resizable()
            .aspectRatio(contentMode: .fit)
            .frame(width: size, height: size)
    }
}

struct WelcomeView: View {
    @Binding var currentPage: Int
    @State private var showMain = false
    @State private var logoOpacity = 0.0

    var body: some View {
        ZStack {
            Color(.systemBackground)
                .ignoresSafeArea()

            VStack(spacing: 48) {
                Spacer()

                if showMain {
                    VStack(spacing: 24) {
                        Image("collielogov2")
                            .resizable()
                            .scaledToFit()
                            .frame(width: 160, height: 160)
                            .transition(.opacity)

                        VStack(spacing: 12) {
                            Text("Welcome to Collie")
                                .font(.system(size: 36, weight: .bold))
                                .foregroundColor(.primary)

                            Text("Built for your college journey")
                                .font(.system(size: 18, weight: .regular))
                                .foregroundColor(.secondary)
                                .multilineTextAlignment(.center)
                                .frame(maxWidth: 320)
                        }

                        VStack(spacing: 16) {
                            Button(action: {
                                withAnimation {
                                    currentPage += 1
                                }
                            }) {
                                Text("Get Started")
                                    .font(.system(size: 20, weight: .semibold))
                                    .frame(maxWidth: .infinity)
                                    .padding(.vertical, 16)
                                    .background(Color.blue)
                                    .foregroundColor(.white)
                                    .cornerRadius(14)
                            }

                            Button(action: {
                                withAnimation {
                                    currentPage = 9
                                }
                            }) {
                                Text("View Saved Reports")
                                    .font(.system(size: 18, weight: .semibold))
                                    .frame(maxWidth: .infinity)
                                    .padding(.vertical, 14)
                                    .background(Color.gray.opacity(0.2))
                                    .foregroundColor(.primary)
                                    .cornerRadius(14)
                            }
                        }
                        .frame(maxWidth: 320) // 💡 Added here to constrain both buttons
                        .shadow(color: Color.blue.opacity(0.4), radius: 10, x: 0, y: 4)
                    }

                    .padding(.horizontal, 20)
                    .transition(.opacity.combined(with: .move(edge: .bottom)))
                } else {
                    VStack(spacing: 32) {
                        CollieLogoView(size: 180)
                            .opacity(logoOpacity)
                            .onAppear {
                                withAnimation(.easeIn(duration: 1.5)) {
                                    logoOpacity = 1.0
                                }
                            }

                        ProgressView()
                            .progressViewStyle(CircularProgressViewStyle(tint: .blue))
                            .scaleEffect(1.4)
                            .onAppear {
                                DispatchQueue.main.asyncAfter(deadline: .now() + 2.0) {
                                    withAnimation(.easeInOut(duration: 0.6)) {
                                        showMain = true
                                    }
                                }
                            }
                    }
                }

                Spacer()
            }
            .padding(.vertical, 60)
        }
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
        if stat.contains("GPA") {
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
                    if stat == "GPA" {
                        // Unweighted GPA input
                        TextField("Enter your unweighted GPA", text: Binding(
                            get: { userStats["Unweighted GPA", default: ""] },
                            set: { newValue in
                                let filtered = newValue.filter { "0123456789.".contains($0) }
                                let decimalCount = filtered.filter { $0 == "." }.count
                                if filtered == newValue && decimalCount <= 1 {
                                    userStats["Unweighted GPA"] = filtered
                                }
                            }
                        ))
                        .keyboardType(.decimalPad)
                        .padding(8)
                        .background(Color(UIColor.systemBackground))
                        .overlay(
                            RoundedRectangle(cornerRadius: 8)
                                .stroke(
                                    (userStats["Unweighted GPA"]?.isEmpty ?? true) || isValidDecimalInput(for: "Unweighted GPA", value: userStats["Unweighted GPA"] ?? "")
                                    ? Color.clear : Color.red,
                                    lineWidth: 2
                                )
                        )
                        
                        // Weighted GPA input
                        TextField("Enter your weighted GPA", text: Binding(
                            get: { userStats["Weighted GPA", default: ""] },
                            set: { newValue in
                                let filtered = newValue.filter { "0123456789.".contains($0) }
                                let decimalCount = filtered.filter { $0 == "." }.count
                                if filtered == newValue && decimalCount <= 1 {
                                    userStats["Weighted GPA"] = filtered
                                }
                            }
                        ))
                        .keyboardType(.decimalPad)
                        .padding(8)
                        .background(Color(UIColor.systemBackground))
                        .overlay(
                            RoundedRectangle(cornerRadius: 8)
                                .stroke(
                                    (userStats["Weighted GPA"]?.isEmpty ?? true) || isValidDecimalInput(for: "Weighted GPA", value: userStats["Weighted GPA"] ?? "")
                                    ? Color.clear : Color.red,
                                    lineWidth: 2
                                )
                        )
                    } else {
                        // Existing single input for other stats
                        TextField("Enter your \(stat)", text: Binding(
                            get: { userStats[stat, default: ""] },
                            set: { newValue in
                                // Digits only for others
                                let filtered = newValue.filter { "0123456789".contains($0) }
                                if filtered == newValue {
                                    userStats[stat] = filtered
                                }
                            }
                        ))
                        .keyboardType(.numberPad)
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
            VStack(spacing: 4) {
                // Top bar with label and dark mode toggle
                HStack(spacing: 8) {
                    CollieLogoView(size: 60)
                    
                    Text("Collie")
                        .font(.title2)
                        .fontWeight(.semibold)
                        .foregroundColor(.primary)
                    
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
                    case 9:
                        SavedReportsListView(appData: appData, currentPage: $currentPage)
                    case 10:
                        SavedReportDetailView(appData: appData, currentPage: $currentPage)
                    default:
                        Text("Done")
                            .foregroundColor(Color.primary)
                    }
                }
                .frame(maxHeight: .infinity)

                // Navigation Buttons
                if currentPage != 0 && currentPage != 5 && currentPage != 6 && currentPage != 9 {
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
