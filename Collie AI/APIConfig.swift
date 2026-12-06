import Foundation

/// Central place for backend settings.
///
/// Values can be overridden with an optional `Secrets.plist` in this folder
/// (git-ignored; copy `Secrets.example.plist` from the repo root):
///   - `BackendBaseURL`: e.g. `http://localhost:5000` for local development
///   - `CollieAPIKey`:   sent as `X-API-Key` when the backend has
///                       `COLLIE_API_KEY` set
enum APIConfig {
    private static let secrets: [String: Any] = {
        guard let url = Bundle.main.url(forResource: "Secrets", withExtension: "plist"),
              let data = try? Data(contentsOf: url),
              let plist = try? PropertyListSerialization.propertyList(from: data, format: nil) as? [String: Any]
        else { return [:] }
        return plist
    }()

    static let baseURL: String = {
        let value = (secrets["BackendBaseURL"] as? String) ?? ""
        return value.isEmpty ? "https://collie-backend-a6qc.onrender.com" : value
    }()

    static let apiKey: String? = {
        let value = (secrets["CollieAPIKey"] as? String) ?? ""
        return value.isEmpty ? nil : value
    }()

    /// Full URL for a backend path such as `/ask_advice`.
    static func url(_ path: String) -> URL? {
        URL(string: baseURL + path)
    }

    /// Adds the JSON content type and, if configured, the app key header.
    static func prepare(_ request: inout URLRequest) {
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        if let apiKey {
            request.setValue(apiKey, forHTTPHeaderField: "X-API-Key")
        }
    }
}
