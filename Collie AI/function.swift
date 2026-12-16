import Foundation

class AppData: ObservableObject {
    @Published var selectedUniversity: String? = nil
    @Published var selectedStats: Set<String> = []
    @Published var userStats: [String: String] = [:]
    @Published var extracurriculars: String = ""
    @Published var honors: String = ""
    @Published var clubs: String = ""
    @Published var resultMessage: String? = nil  // Holds GPT summary
    @Published var selectedCategory: String? = nil
    @Published var selectedMajor: String? = nil
    @Published var gptSummary: String?
    @Published var allColleges: [String] = []
    @Published var isLoadingColleges = false
    @Published var collegesError: String? = nil
    @Published var currentSavedReport: SavedReport? = nil
    @Published var hasRated: Bool {
        didSet {
            UserDefaults.standard.set(hasRated, forKey: "hasRated")
        }
        
    }
    @Published var savedReports: [SavedReport] = [] {
        didSet {
            saveReportsToUserDefaults()
        }
    }
        
    func saveReport(university: String, major: String, summary: GPTSummaryResponse) {
            let report = SavedReport(
                timestamp: Date(),
                university: university,
                major: major,
                overallScore: summary.overallScore,
                overallExplanation: summary.overallExplanation,
                categoryRatings: summary.categoryRatings
            )
            savedReports.insert(report, at: 0)
            saveReportsToUserDefaults()
        }
    

    init() {
        self.hasRated = UserDefaults.standard.bool(forKey: "hasRated")
        loadReportsFromUserDefaults()
    }
    
    func saveReportsToUserDefaults() {
        do {
            let data = try JSONEncoder().encode(savedReports)
            UserDefaults.standard.set(data, forKey: "savedReports")
        } catch {
            print("Failed to save reports: \(error)")
        }
    }
    
    func loadReportsFromUserDefaults() {
        guard let data = UserDefaults.standard.data(forKey: "savedReports") else { return }
        do {
            let reports = try JSONDecoder().decode([SavedReport].self, from: data)
            self.savedReports = reports
        } catch {
            print("Failed to load reports: \(error)")
        }
    }


    /// Fetches the list of all supported colleges from our backend.
    /// PRIVACY NOTE: This call does NOT transmit any user-entered data
    /// and does NOT involve OpenAI. No consent is required for this call.
    func fetchAllColleges() {
        isLoadingColleges = true
        collegesError = nil
        APIClient.get("/all-colleges", as: [String].self) { result in
            self.isLoadingColleges = false
            switch result {
            case .success(let colleges):
                self.allColleges = colleges.sorted()
            case .failure(let error):
                self.collegesError = error.displayMessage
            }
        }
    }

    /// Validates if all selected stats have valid inputs.
    var statsInputAreValid: Bool {
        for stat in selectedStats {
            if stat == "GPA" {
                // For GPA, check both weighted and unweighted exist and valid
                guard let unweighted = userStats["Unweighted GPA"], !unweighted.isEmpty,
                      let weighted = userStats["Weighted GPA"], !weighted.isEmpty,
                      let unweightedVal = Double(unweighted), unweightedVal >= 0, unweightedVal <= 5.0,
                      let weightedVal = Double(weighted), weightedVal >= 0, weightedVal <= 5.0 else {
                    return false
                }
            } else {
                // For other stats, just check the stat key
                guard let value = userStats[stat], !value.isEmpty else { return false }
                
                switch stat {
                case "APS":
                    guard let intValue = Int(value), intValue >= 0, intValue <= 20 else { return false }
                case "SAT Score":
                    guard let intValue = Int(value), intValue >= 0, intValue <= 1600 else { return false }
                case "ACT Score":
                    guard let intValue = Int(value), intValue >= 0, intValue <= 36 else { return false }
                case "Class Rank":
                    guard let intValue = Int(value), intValue >= 1 else { return false }
                default:
                    break
                }
            }
        }
        return true
    }

    var hasEnteredExtracurriculars: Bool {
        !extracurriculars.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty ||
        !honors.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty ||
        !clubs.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
    }
}

// MARK: - Networking functions

// MARK: - AI Networking Functions
//
// PRIVACY COMPLIANCE: Apple App Store Review Guidelines 5.1.1(i) and 5.1.2(i)
//
// Every function below transmits user-entered personal data (academic stats,
// extracurricular activities, target college, intended major) to our backend
// (APIConfig.baseURL), which forwards it to OpenAI to generate
// AI college advising responses.
//
// CALLERS MUST ENSURE that the user has explicitly accepted the AI Data
// Processing & Privacy consent screen (hasAcceptedAIConsent == true in
// UserDefaults) before invoking any of these functions.
//
// Data transmitted per call:
//   sendStatsToBackend:      college, user_stats (GPA, SAT/ACT, class rank, APs)
//   fetchRealGPTSummary:     college, user_stats, extracurriculars, honors, clubs, major
//   sendGPTAdvicePrompt:     college, user_stats, extracurriculars, honors, clubs,
//                            major, user chat message

/// Reply from /analyze/stats (only the field the app shows).
struct StatsResponse: Decodable {
    let message: String
}

/// Sends academic stats to the backend for an initial stats check.
/// Transmits: college name, academic stats dictionary.
/// Recipient: collie-backend only (this endpoint does not call OpenAI).
/// `completion` always runs, on the main thread.
func sendStatsToBackend(college: String, userStats: [String: String],
                        completion: @escaping (Result<String, APIError>) -> Void) {
    let payload: [String: Any] = [
        "college": college,
        "user_stats": userStats
    ]
    APIClient.post("/analyze/stats", body: payload, as: StatsResponse.self) { result in
        completion(result.map(\.message))
    }
}

// MARK: - Models

struct CategoryRating: Identifiable, Codable, Equatable {
    let id: UUID = UUID() // Generate locally, don't decode
    let title: String
    let score: Double
    let explanation: String

    enum CodingKeys: String, CodingKey {
        case title, score, explanation
    }

    static func == (lhs: CategoryRating, rhs: CategoryRating) -> Bool {
        lhs.id == rhs.id
    }
}

struct GPTSummaryResponse: Codable {
    let college: String
    let categoryRatings: [CategoryRating]
    let overallScore: Double
    let overallExplanation: String
}

/// Fetches the full GPT-generated admission chances summary.
/// Transmits: college, user stats, extracurriculars, honors, clubs, major.
/// Recipient: collie-backend → OpenAI.
/// `completion` always runs, on the main thread.
func fetchRealGPTSummary(
    college: String,
    userStats: [String: String],
    extracurriculars: String,
    honors: String,
    clubs: String,
    major: String?,
    completion: @escaping (Result<GPTSummaryResponse, APIError>) -> Void
) {
    let payload: [String: Any] = [
        "college": college,
        "user_stats": userStats,
        "extracurriculars": extracurriculars,
        "honors": honors,
        "clubs": clubs,
        "major": major ?? "N/A"
    ]
    APIClient.post("/api/gpt-summary", body: payload, as: GPTSummaryResponse.self, completion: completion)
}
