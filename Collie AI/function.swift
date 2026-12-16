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
    @Published var allColleges: [String] = []   // college keys, as the screens list them
    /// Scorecard ID for each college key that has one (from GET /v1/colleges).
    var collegeIDs: [String: Int] = [:]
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
        APIClient.get("/v1/colleges", as: CollegeList.self) { result in
            self.isLoadingColleges = false
            switch result {
            case .success(let list):
                self.collegeIDs = Dictionary(
                    list.colleges.compactMap { c in c.id.map { (c.key, $0) } },
                    uniquingKeysWith: { first, _ in first }
                )
                self.allColleges = list.colleges.map(\.key).sorted()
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
//   sendStatsToBackend:      college ID only (no student data)
//   fetchRealGPTSummary:     college, user_stats, extracurriculars, honors, clubs, major
//   sendGPTAdvicePrompt:     college, user_stats, extracurriculars, honors, clubs,
//                            major, user chat message

// MARK: - API v1 shapes (see collie-backend/docs/api-v1.md)

struct CollegeSummary: Decodable {
    let id: Int?
    let key: String
    let name: String
    let state: String?
    let has_data: Bool
}

struct CollegeList: Decodable {
    let colleges: [CollegeSummary]
}

/// Reply from GET /v1/colleges/{id} (only checked for success today).
struct CollegeStatsResponse: Decodable {
    let admission_rate: Double?
    let average_sat: Int?
    let average_act: Double?
}

struct ReportResponse: Decodable {
    struct College: Decodable { let id: Int?; let key: String?; let name: String; let has_data: Bool }
    struct Overall: Decodable { let score: Double; let explanation: String; let capped_by_selectivity: Bool }
    let college: College
    let overall: Overall
    let categories: [CategoryRating]
}

/// How the server should identify the college: its Scorecard ID when the
/// app knows one, else the college key the student picked.
func collegeFields(_ college: String, ids: [String: Int]) -> [String: Any] {
    if let id = ids[college] {
        return ["college_id": id]
    }
    return ["college_key": college]
}

/// Checks the server has numbers for the chosen college.
/// Transmits: the college's ID only (no student data, no OpenAI).
/// `completion` always runs, on the main thread.
func sendStatsToBackend(college: String, collegeIDs: [String: Int],
                        completion: @escaping (Result<String, APIError>) -> Void) {
    guard let id = collegeIDs[college] else {
        // A college without official data: the full report still works, without school numbers.
        DispatchQueue.main.async {
            completion(.failure(APIError(code: "not_found", message: "No data for this college.", requestID: nil)))
        }
        return
    }
    APIClient.get("/v1/colleges/\(id)", as: CollegeStatsResponse.self) { result in
        completion(result.map { _ in "See your results below!" })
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
    collegeIDs: [String: Int],
    userStats: [String: String],
    extracurriculars: String,
    honors: String,
    clubs: String,
    major: String?,
    completion: @escaping (Result<GPTSummaryResponse, APIError>) -> Void
) {
    var payload = collegeFields(college, ids: collegeIDs)
    payload["stats"] = userStats
    payload["extracurriculars"] = extracurriculars
    payload["honors"] = honors
    payload["clubs"] = clubs
    payload["major"] = major ?? "N/A"

    APIClient.post("/v1/reports", body: payload, as: ReportResponse.self) { result in
        // The screens and saved reports keep using GPTSummaryResponse.
        completion(result.map { report in
            GPTSummaryResponse(
                college: college,
                categoryRatings: report.categories,
                overallScore: report.overall.score,
                overallExplanation: report.overall.explanation
            )
        })
    }
}
