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
        guard let url = URL(string: "https://collie-backend-a6qc.onrender.com/all-colleges") else { return }

        URLSession.shared.dataTask(with: url) { data, response, error in
            if let data = data,
               let decoded = try? JSONDecoder().decode([String].self, from: data) {
                DispatchQueue.main.async {
                    self.allColleges = decoded.sorted()
                }
            } else {
                print("Failed to decode colleges list")
            }
        }.resume()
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
// at collie-backend-a6qc.onrender.com, which forwards it to OpenAI to generate
// AI college advising responses.
//
// CALLERS MUST ENSURE that the user has explicitly accepted the AI Data
// Processing & Privacy consent screen (hasAcceptedAIConsent == true in
// UserDefaults) before invoking any of these functions.
//
// Data transmitted per call:
//   sendStatsToBackend:      college, user_stats (GPA, SAT/ACT, class rank, APs)
//   fetchComparisonData:     college, user_stats
//   fetchImprovementAdvice:  college, user_stats, extracurriculars, honors, clubs, major
//   fetchRealGPTSummary:     college, user_stats, extracurriculars, honors, clubs,
//                            average_gpa, admission_rate, major
//   sendGPTAdvicePrompt:     college, user_stats, extracurriculars, honors, clubs,
//                            major, user chat message

/// Sends academic stats to the backend for an initial stats analysis.
/// Transmits: college name, academic stats dictionary.
/// Recipient: collie-backend → OpenAI.
func sendStatsToBackend(college: String, userStats: [String: String], completion: @escaping (String) -> Void) {
    guard let url = URL(string: "https://collie-backend-a6qc.onrender.com/analyze/stats") else {
        print("Invalid URL")
        return
    }
    let payload: [String: Any] = [
        "college": college,
        "user_stats": userStats
    ]
    var request = URLRequest(url: url)
    request.httpMethod = "POST"
    request.setValue("application/json", forHTTPHeaderField: "Content-Type")
    do {
        request.httpBody = try JSONSerialization.data(withJSONObject: payload)
    } catch {
        print("Error serializing JSON: \(error)")
        return
    }
    URLSession.shared.dataTask(with: request) { data, _, error in
        if let error = error {
            print("Request error:", error)
            return
        }
        guard let data = data else {
            print("No data received")
            return
        }
        do {
            if let json = try JSONSerialization.jsonObject(with: data) as? [String: Any] {
                let message = json["message"] as? String ?? "No message"
                completion(message)
            } else {
                print("Invalid response format")
            }
        } catch {
            print("Failed to decode response:", error)
        }
    }.resume()
}

/// Fetches detailed comparison data for the AdmissionChancesView.
/// Transmits: college name, academic stats dictionary.
/// Recipient: collie-backend → OpenAI.
func fetchComparisonData(college: String, userStats: [String: String], completion: @escaping ([String: Any]?) -> Void) {
    guard let url = URL(string: "https://collie-backend-a6qc.onrender.com/analyze/stats") else {
        print("Invalid URL")
        completion(nil)
        return
    }
    let payload: [String: Any] = [
        "college": college,
        "user_stats": userStats
    ]
    var request = URLRequest(url: url)
    request.httpMethod = "POST"
    request.setValue("application/json", forHTTPHeaderField: "Content-Type")
    do {
        request.httpBody = try JSONSerialization.data(withJSONObject: payload)
    } catch {
        print("Error serializing JSON:", error)
        completion(nil)
        return
    }
    URLSession.shared.dataTask(with: request) { data, _, error in
        if let error = error {
            print("Request error:", error)
            completion(nil)
            return
        }
        guard let data = data else {
            print("No data received")
            completion(nil)
            return
        }
        do {
            if let json = try JSONSerialization.jsonObject(with: data) as? [String: Any] {
                completion(json)
            } else {
                print("Invalid response format")
                completion(nil)
            }
        } catch {
            print("Failed to decode response:", error)
            completion(nil)
        }
    }.resume()
}

/// Fetches AI improvement advice.
/// Transmits: college, user stats, extracurriculars, honors, clubs, major.
/// Recipient: collie-backend → OpenAI.
func fetchImprovementAdvice(
    college: String,
    message: String,
    userStats: [String: String],
    extracurriculars: String,
    honors: String,
    clubs: String,
    major: String?,
    completion: @escaping (String) -> Void
) {
    guard let url = URL(string: "https://collie-backend-a6qc.onrender.com/api/gpt-summary") else {
        completion("Invalid server URL")
        return
    }

    let payload: [String: Any] = [
        "college": college,
        "user_stats": userStats,
        "extracurriculars": extracurriculars,
        "honors": honors,
        "clubs": clubs,
        "major": major ?? "N/A"  // <-- pass real major here
    ]

    var request = URLRequest(url: url)
    request.httpMethod = "POST"
    request.setValue("application/json", forHTTPHeaderField: "Content-Type")
    request.httpBody = try? JSONSerialization.data(withJSONObject: payload)

    URLSession.shared.dataTask(with: request) { data, _, error in
        guard let data = data, error == nil else {
            completion("Failed to connect to server.")
            return
        }

        if let json = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
           let summary = json["summary"] as? String {
            completion(summary)
        } else {
            completion("Unexpected response from server.")
        }
    }.resume()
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
/// Transmits: college, user stats, extracurriculars, honors, clubs,
///            average GPA, admission rate, major.
/// Recipient: collie-backend → OpenAI.
func fetchRealGPTSummary(
    college: String,
    userStats: [String: String],
    extracurriculars: String,
    honors: String,
    clubs: String,
    averageGPA: Double?,
    admissionRate: Double?,
    major: String?,
    completion: @escaping (Result<GPTSummaryResponse, Error>) -> Void
) {
    guard let url = URL(string: "https://collie-backend-a6qc.onrender.com/api/gpt-summary") else {
        completion(.failure(NSError(domain: "", code: -1, userInfo: [NSLocalizedDescriptionKey: "Invalid URL"])))
        return
    }

    // Send all user stats as-is, including both GPAs
    let filteredUserStats = userStats


    let payload: [String: Any?] = [
        "college": college,
        "user_stats": filteredUserStats,
        "extracurriculars": extracurriculars,
        "honors": honors,
        "clubs": clubs,
        "average_gpa": averageGPA,
        "admission_rate": admissionRate,
        "major": major ?? "N/A"
    ]

    var request = URLRequest(url: url)
    request.httpMethod = "POST"
    request.setValue("application/json", forHTTPHeaderField: "Content-Type")

    do {
        request.httpBody = try JSONSerialization.data(withJSONObject: payload.compactMapValues { $0 }, options: [])
    } catch {
        completion(.failure(error))
        return
    }

    URLSession.shared.dataTask(with: request) { data, _, error in
        if let error = error {
            completion(.failure(error))
            return
        }

        guard let data = data else {
            completion(.failure(NSError(domain: "", code: -1, userInfo: [NSLocalizedDescriptionKey: "No data received"])))
            return
        }

        do {
            let decodedResponse = try JSONDecoder().decode(GPTSummaryResponse.self, from: data)
            completion(.success(decodedResponse))
        } catch {
            print("Decoding error:", error)
            completion(.failure(error))
        }
    }.resume()
}
