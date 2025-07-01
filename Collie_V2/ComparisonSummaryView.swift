import SwiftUI

struct ComparisonSummaryView: View {
    @ObservedObject var appData: AppData
    @Binding var currentPage: Int
    @State private var isLoading = true
    @State private var errorMessage: String?
    @State private var gptLoading = false
    @State private var gptError: String?
    
    @State private var categoryRatings: [CategoryRating] = []

    @State private var showingInfoFor: CategoryRating?
    
    func colorForScore(_ score: Double) -> Color {
        let normalized = score / 100
        return Color(red: 1 - normalized, green: normalized, blue: 0)
    }
    
    var body: some View {
        VStack(spacing: 20) {
            if isLoading {
                ProgressView("Fetching comparison...")
                    .onAppear {
                        fetchComparison()
                    }
            } else if let errorMessage = errorMessage {
                Text("Error: \(errorMessage)")
                    .foregroundColor(.red)
                    .multilineTextAlignment(.center)
                    .padding()
            } else {
                ScrollView {
                    VStack(spacing: 16) {
                        Text("Primary Stats")
                            .font(.title)
                            .bold()
                        
                        Divider()
                        
                        Text("Your GPA: \(appData.userStats["GPA"] ?? "N/A")")
                        Text("Your SAT Score: \(appData.userStats["SAT Score"] ?? "N/A")")
                        
                        Divider()
                        
                        if gptLoading {
                            ProgressView("Generating summary...")
                                .padding()
                        } else if let gptSummary = appData.gptSummary {
                            Text(gptSummary)
                                .font(.body)
                                .padding()
                                .multilineTextAlignment(.leading)
                        } else if let gptError = gptError {
                            Text("GPT Summary Error: \(gptError)")
                                .foregroundColor(.red)
                        }
                        
                        VStack(alignment: .leading, spacing: 16) {
                            ForEach(categoryRatings) { category in
                                HStack {
                                    Text(category.title)
                                        .bold()
                                    Spacer()
                                    Text("\(Int(category.score)) / 100")
                                        .foregroundColor(colorForScore(category.score))
                                    Button(action: {
                                        showingInfoFor = category
                                    }) {
                                        Image(systemName: "info.circle")
                                            .foregroundColor(.blue)
                                    }
                                }
                                ProgressView(value: category.score, total: 100)
                                    .progressViewStyle(LinearProgressViewStyle(tint: colorForScore(category.score)))
                            }
                        }
                        .padding(.horizontal)
                        
                        Spacer()
                        
                        Button(action: {
                            withAnimation {
                                currentPage = 0 // Go back to WelcomeView
                            }
                        }) {
                            HStack {
                                Image(systemName: "house")
                                Text("Home").bold()
                            }
                            .padding()
                            .frame(maxWidth: .infinity)
                            .background(Color.gray.opacity(0.2))
                            .foregroundColor(Color.primary)
                            .cornerRadius(10)
                        }
                        .padding(.horizontal)
                        
                        Button(action: {
                            withAnimation {
                                currentPage = 7 // Go to GPTChatView
                            }
                        }) {
                            HStack {
                                Image(systemName: "message.fill")
                                Text("Ask Collie for Advice").bold()
                            }
                            .padding()
                            .frame(maxWidth: .infinity)
                            .background(Color.blue)
                            .foregroundColor(.white)
                            .cornerRadius(10)
                        }
                        .padding(.horizontal)
                    }
                    .padding()
                }
            }
        }
        .alert(item: $showingInfoFor) { category in
            Alert(title: Text(category.title),
                  message: Text(category.explanation),
                  dismissButton: .default(Text("Got it!")))
        }
        .onAppear {
            if !isLoading { generateGPTSummary() }
        }
        .onChange(of: isLoading) { newValue in
            if !newValue { generateGPTSummary() }
        }
    }
    
    func fetchComparison() {
        guard let college = appData.selectedUniversity else {
            errorMessage = "No university selected."
            isLoading = false
            return
        }
        fetchComparisonData(college: college, userStats: appData.userStats) { json in
            DispatchQueue.main.async {
                isLoading = false
                guard json != nil else {
                    errorMessage = "Failed to load data."
                    return
                }
                // No need to process GPA or admission rate here since not shown
            }
        }
    }
    
    func generateGPTSummary() {
        guard let college = appData.selectedUniversity else {
            gptError = "No university selected."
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
                switch result {
                case .success(let ratings):
                    self.categoryRatings = ratings
                case .failure(let error):
                    self.gptError = "GPT Error: \(error.localizedDescription)"
                }
            }
        }
    }
}
