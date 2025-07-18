import Foundation

struct SavedReport: Codable, Identifiable, Equatable {
    let id: UUID = UUID()
    let timestamp: Date
    let university: String
    let major: String
    let overallScore: Double
    let overallExplanation: String
    let categoryRatings: [CategoryRating]
}
