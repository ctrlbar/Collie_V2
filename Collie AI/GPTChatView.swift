import SwiftUI

struct ChatMessage: Identifiable {
    let id = UUID()
    let text: String
    let isUser: Bool
}

struct GPTChatView: View {
    @ObservedObject var appData: AppData
    @Binding var currentPage: Int

    /// Secondary enforcement: AI input is disabled if consent was never granted.
    @AppStorage("hasAcceptedAIConsent") private var hasAcceptedAIConsent = false

    @State private var messages: [ChatMessage] = [
        ChatMessage(text: "How can I help?", isUser: false)
    ]
    @State private var userInput: String = ""
    @State private var isLoading = false

    let samplePrompts = [
        "What relevant awards should I get?",
        "How can I improve my extracurriculars?",
        "Do I need more APs?",
        "How can I stand out for my major?",
        "What do top schools look for in applicants?"
    ]

    var body: some View {
        VStack {
            // Chat scroll view
            ScrollViewReader { proxy in
                ScrollView {
                    VStack(alignment: .leading, spacing: 12) {
                        // Sample prompt chips — also gated on consent (Apple 5.1.1(i)/5.1.2(i))
                        if messages.count == 1 && !isLoading && hasAcceptedAIConsent {
                            ScrollView(.horizontal, showsIndicators: false) {
                                HStack(spacing: 12) {
                                    ForEach(samplePrompts, id: \.self) { prompt in
                                        Button(action: {
                                            sendUserMessage(prompt)
                                        }) {
                                            Text(prompt)
                                                .padding(.horizontal, 12)
                                                .padding(.vertical, 8)
                                                .background(Color.blue.opacity(0.15))
                                                .foregroundColor(.blue)
                                                .cornerRadius(16)
                                        }
                                    }
                                }
                                .padding(.horizontal)
                                .padding(.top, 8)
                            }
                        }

                        // Messages
                        ForEach(messages) { message in
                            HStack {
                                if message.isUser {
                                    Spacer()
                                    Text(message.text)
                                        .padding(10)
                                        .background(Color.blue)
                                        .foregroundColor(.white)
                                        .cornerRadius(12)
                                        .frame(maxWidth: 300, alignment: .trailing)
                                } else {
                                    Text(message.text)
                                        .padding(10)
                                        .background(Color.gray.opacity(0.2))
                                        .foregroundColor(.primary)
                                        .cornerRadius(12)
                                        .frame(maxWidth: 300, alignment: .leading)
                                    Spacer()
                                }
                            }
                        }

                        if isLoading {
                            HStack {
                                ProgressView()
                                    .progressViewStyle(CircularProgressViewStyle())
                                Text("Thinking...")
                                    .foregroundColor(.gray)
                                Spacer()
                            }
                            .padding(.horizontal)
                        }
                    }
                    .padding(.vertical)
                    .onChange(of: messages.count) { _ in
                        // Scroll to bottom when new message added
                        if let last = messages.last {
                            withAnimation {
                                proxy.scrollTo(last.id, anchor: .bottom)
                            }
                        }
                    }
                }
            }

            Divider()

            // Input bar with small send button
            HStack {
                TextField("Ask your question...", text: $userInput)
                    .textFieldStyle(RoundedBorderTextFieldStyle())
                    .disabled(isLoading || !hasAcceptedAIConsent)

                Button(action: {
                    if !userInput.trimmingCharacters(in: .whitespaces).isEmpty {
                        sendUserMessage(userInput)
                        userInput = ""
                    }
                }) {
                    Image(systemName: "paperplane.fill")
                        .foregroundColor(userInput.trimmingCharacters(in: .whitespaces).isEmpty || !hasAcceptedAIConsent ? .gray : .blue)
                }
                .disabled(userInput.trimmingCharacters(in: .whitespaces).isEmpty || isLoading || !hasAcceptedAIConsent)
            }
            .padding(.horizontal)
            .padding(.bottom, 8)
        }
        .navigationBarBackButtonHidden(true)
        .navigationBarHidden(true)
        .padding(.top)
    }

    func sendUserMessage(_ text: String) {
        // PRIVACY GUARD — final failsafe (Apple 5.1.1(i) / 5.1.2(i)):
        // Do not transmit user messages to OpenAI under any circumstance
        // unless the user has explicitly accepted the AI consent disclosure.
        // This guard protects all callers: the text field send button AND
        // the sample-prompt chip buttons.
        guard hasAcceptedAIConsent else { return }

        // Append user message
        messages.append(ChatMessage(text: text, isUser: true))
        isLoading = true

        // Call backend
        sendGPTAdvicePrompt(
            college: appData.selectedUniversity ?? "",
            userStats: appData.userStats,
            extracurriculars: appData.extracurriculars,
            honors: appData.honors,
            clubs: appData.clubs,
            majorCategory: appData.selectedCategory ?? "",
            prompt: text
        ) { result in
            DispatchQueue.main.async {
                // Append GPT response
                messages.append(ChatMessage(text: result, isUser: false))
                isLoading = false
            }
        }
    }

    func sendGPTAdvicePrompt(
        college: String,
        userStats: [String: String],
        extracurriculars: String,
        honors: String,
        clubs: String,
        majorCategory: String,
        prompt: String,
        completion: @escaping (String) -> Void
    ) {
        guard let url = URL(string: "https://collie-backend-a6qc.onrender.com/ask_advice") else {
            completion("Invalid backend URL.")
            return
        }

        let payload: [String: Any] = [
            "college": college,
            "user_stats": userStats,
            "extracurriculars": extracurriculars,
            "honors": honors,
            "clubs": clubs,
            "major": majorCategory,
            "question": prompt  // backend expects "question"
        ]

        var request = URLRequest(url: url)
        request.httpMethod = "POST"
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")

        do {
            request.httpBody = try JSONSerialization.data(withJSONObject: payload)
        } catch {
            completion("Failed to encode request.")
            return
        }

        URLSession.shared.dataTask(with: request) { data, _, error in
            if let error = error {
                completion("Error: \(error.localizedDescription)")
                return
            }
            guard let data = data else {
                completion("No data received from server.")
                return
            }

            // Decode JSON advice response
            if let adviceResponse = try? JSONDecoder().decode(AdviceResponse.self, from: data) {
                completion(adviceResponse.advice)
            } else if let responseString = String(data: data, encoding: .utf8) {
                completion(responseString)
            } else {
                completion("Unable to decode server response.")
            }
        }.resume()
    }
}

struct AdviceResponse: Decodable {
    let advice: String
}
