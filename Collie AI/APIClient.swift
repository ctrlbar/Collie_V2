import Foundation

/// A failed call to the Collie backend, with a message that is safe to show.
///
/// The backend sends every error as
/// `{"error": "<readable message>", "code": "<stable code>", "request_id": "<id>"}`
/// (see collie-backend/collie/errors.py). `code` lets the app react to a kind
/// of failure; `requestID` matches the server log line for the request.
struct APIError: Error, LocalizedError {
    let code: String
    let message: String
    let requestID: String?

    var errorDescription: String? { message }

    /// Worth offering "Try again" (as opposed to a bad request).
    var isRetryable: Bool {
        ["ai_timeout", "ai_busy", "ai_unavailable", "ai_bad_response", "internal",
         "timeout", "offline", "network", "rate_limited"].contains(code)
    }

    /// Message plus a short reference a student can quote when reporting a problem.
    var displayMessage: String {
        guard let requestID, !requestID.isEmpty else { return message }
        return "\(message)\n\nReference: \(requestID)"
    }

    static let invalidURL = APIError(code: "invalid_url", message: "The app couldn't reach the server address.", requestID: nil)
    static let unreadable = APIError(code: "unreadable", message: "The server sent an answer the app couldn't read. Please try again.", requestID: nil)
}

/// The one way the app talks to the backend: a time limit on every request,
/// and every failure turned into an `APIError`.
enum APIClient {
    /// The server's own AI time limit is 40s; the extra room covers Render
    /// waking a sleeping server, which can take most of a minute.
    static let session: URLSession = {
        let config = URLSessionConfiguration.default
        config.timeoutIntervalForRequest = 75
        config.timeoutIntervalForResource = 90
        config.waitsForConnectivity = false
        return URLSession(configuration: config)
    }()

    private struct ErrorBody: Decodable {
        let error: String?
        let code: String?
        let request_id: String?
    }

    /// GET `path` and decode the reply as `T`. `completion` runs on the main thread.
    static func get<T: Decodable>(_ path: String, as type: T.Type,
                                  completion: @escaping (Result<T, APIError>) -> Void) {
        guard let url = APIConfig.url(path) else {
            DispatchQueue.main.async { completion(.failure(.invalidURL)) }
            return
        }
        var request = URLRequest(url: url)
        request.httpMethod = "GET"
        APIConfig.prepare(&request)
        send(request, as: type, completion: completion)
    }

    /// POST `body` as JSON to `path` and decode the reply as `T`. `completion` runs on the main thread.
    static func post<T: Decodable>(_ path: String, body: [String: Any], as type: T.Type,
                                   completion: @escaping (Result<T, APIError>) -> Void) {
        guard let url = APIConfig.url(path) else {
            DispatchQueue.main.async { completion(.failure(.invalidURL)) }
            return
        }
        var request = URLRequest(url: url)
        request.httpMethod = "POST"
        APIConfig.prepare(&request)
        do {
            request.httpBody = try JSONSerialization.data(withJSONObject: body)
        } catch {
            DispatchQueue.main.async {
                completion(.failure(APIError(code: "bad_input", message: "The app couldn't prepare your request.", requestID: nil)))
            }
            return
        }
        send(request, as: type, completion: completion)
    }

    private static func send<T: Decodable>(_ request: URLRequest, as type: T.Type,
                                           completion: @escaping (Result<T, APIError>) -> Void) {
        session.dataTask(with: request) { data, response, error in
            let result: Result<T, APIError> = {
                if let error { return .failure(networkError(error)) }
                guard let http = response as? HTTPURLResponse, let data else { return .failure(.unreadable) }
                let requestID = http.value(forHTTPHeaderField: "X-Request-ID")

                guard (200..<300).contains(http.statusCode) else {
                    let body = try? JSONDecoder().decode(ErrorBody.self, from: data)
                    return .failure(APIError(
                        code: body?.code ?? "http_\(http.statusCode)",
                        message: body?.error ?? "Something went wrong on our side. Please try again.",
                        requestID: body?.request_id ?? requestID
                    ))
                }
                guard let decoded = try? JSONDecoder().decode(T.self, from: data) else {
                    return .failure(APIError(code: "unreadable", message: APIError.unreadable.message, requestID: requestID))
                }
                return .success(decoded)
            }()
            DispatchQueue.main.async { completion(result) }
        }.resume()
    }

    private static func networkError(_ error: Error) -> APIError {
        let urlError = error as? URLError
        switch urlError?.code {
        case .timedOut:
            return APIError(code: "timeout", message: "The server took too long to answer. Please try again.", requestID: nil)
        case .notConnectedToInternet, .networkConnectionLost, .dataNotAllowed:
            return APIError(code: "offline", message: "You appear to be offline. Check your connection and try again.", requestID: nil)
        default:
            return APIError(code: "network", message: "Couldn't reach the Collie server. Please try again.", requestID: nil)
        }
    }
}
