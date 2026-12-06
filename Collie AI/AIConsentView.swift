//
//  AIConsentView.swift
//  Collie_V2
//
//  PRIVACY COMPLIANCE: Apple App Store Review Guidelines 5.1.1(i) and 5.1.2(i)
//
//  This screen is required because Collie transmits user-entered data to OpenAI
//  (via our backend) to generate AI-powered college advising responses. Apple
//  requires apps to disclose what data is collected, who receives it, and to
//  obtain explicit user consent before any such transmission occurs.
//
//  This consent screen:
//    - Explains exactly which data is sent (chat messages, GPA, test scores,
//      intended major, extracurriculars, target colleges, and any other text)
//    - Identifies the recipient (OpenAI, via our backend proxy)
//    - States the sole purpose (generating AI college advising responses)
//    - Warns users to avoid highly sensitive personal information
//    - Requires an explicit "Continue" tap before ANY network request is made
//    - Persists the decision in UserDefaults so it is shown only once
//

import SwiftUI

struct AIConsentView: View {

    // MARK: - Public interface

    /// Called when the user taps "Continue" — grants consent and dismisses.
    var onAccept: () -> Void

    // MARK: - Animation state

    @State private var logoScale: CGFloat = 0.7
    @State private var logoOpacity: Double = 0.0
    @State private var contentOffset: CGFloat = 40
    @State private var contentOpacity: Double = 0.0

    // MARK: - Body

    var body: some View {
        ZStack {

            // ── Background ───────────────────────────────────────────────────
            LinearGradient(
                colors: [
                    Color(red: 0.05, green: 0.07, blue: 0.18),
                    Color(red: 0.08, green: 0.12, blue: 0.30)
                ],
                startPoint: .topLeading,
                endPoint: .bottomTrailing
            )
            .ignoresSafeArea()

            Circle()
                .fill(Color.blue.opacity(0.08))
                .frame(width: 400, height: 400)
                .offset(x: -120, y: -200)
                .blur(radius: 60)

            Circle()
                .fill(Color.indigo.opacity(0.10))
                .frame(width: 350, height: 350)
                .offset(x: 160, y: 280)
                .blur(radius: 60)

            // ── Scrollable content ───────────────────────────────────────────
            VStack(spacing: 0) {
                ScrollView(showsIndicators: false) {
                    VStack(spacing: 0) {
                        Spacer().frame(height: 48)

                        // Shield icon
                        ZStack {
                            Circle()
                                .fill(Color.white.opacity(0.06))
                                .frame(width: 100, height: 100)

                            // lock.shield.fill is available from iOS 14+ — safe for our iOS 17.4 target
                            Image(systemName: "lock.shield.fill")
                                .font(.system(size: 46, weight: .medium))
                                .foregroundStyle(
                                    LinearGradient(
                                        colors: [Color(red: 0.45, green: 0.70, blue: 1.0), Color.blue],
                                        startPoint: .top,
                                        endPoint: .bottom
                                    )
                                )
                        }
                        .scaleEffect(logoScale)
                        .opacity(logoOpacity)
                        .padding(.bottom, 24)

                        // Title
                        Text("AI Data Processing & Privacy")
                            .font(.system(size: 26, weight: .bold, design: .rounded))
                            .foregroundColor(.white)
                            .multilineTextAlignment(.center)
                            .padding(.horizontal, 24)
                            .offset(y: contentOffset)
                            .opacity(contentOpacity)

                        Rectangle()
                            .fill(Color.white.opacity(0.12))
                            .frame(height: 1)
                            .padding(.horizontal, 32)
                            .padding(.vertical, 24)
                            .offset(y: contentOffset)
                            .opacity(contentOpacity)

                        // ── Disclosure body (Apple 5.1.1(i) / 5.1.2(i)) ─────
                        VStack(alignment: .leading, spacing: 18) {

                            // 1. What data is sent and to whom
                            disclosureRow(
                                icon: "brain.head.profile",
                                title: "What we send to OpenAI",
                                body: "Collie uses OpenAI to power its AI college advisor. When you use any AI feature, the information you have entered — including chat messages, GPA, SAT/ACT scores, intended major, extracurricular activities, target colleges, and any other text you choose to share — is transmitted to OpenAI through our secure backend."
                            )

                            // 2. Purpose limitation
                            disclosureRow(
                                icon: "target",
                                title: "How your data is used",
                                body: "Your information is used solely to generate personalized AI college advising responses. It is not used for advertising, profiling, or any other purpose."
                            )

                            // 3. Sensitive data warning
                            disclosureRow(
                                icon: "exclamationmark.triangle.fill",
                                title: "Avoid highly sensitive information",
                                body: "Please do not enter Social Security numbers, passwords, financial account numbers, medical records, or any other highly sensitive personal information into Collie."
                            )

                            // 4. Consent notice
                            disclosureRow(
                                icon: "hand.raised.fill",
                                title: "Your consent",
                                body: "By tapping \"Continue\", you consent to the above data being transmitted to OpenAI for AI processing. You may withdraw consent at any time by deleting the app."
                            )
                        }
                        .padding(.horizontal, 24)
                        .offset(y: contentOffset)
                        .opacity(contentOpacity)

                        Spacer().frame(height: 32)
                    }
                }

                // ── Buttons (always visible, outside ScrollView) ─────────────
                VStack(spacing: 14) {

                    // Primary: Continue (grants consent)
                    Button(action: onAccept) {
                        HStack(spacing: 8) {
                            Image(systemName: "checkmark.circle.fill")
                                .font(.system(size: 18))
                            Text("Continue")
                                .font(.system(size: 18, weight: .semibold, design: .rounded))
                        }
                        .frame(maxWidth: .infinity)
                        .padding(.vertical, 17)
                        .background(
                            LinearGradient(
                                colors: [Color(red: 0.25, green: 0.55, blue: 1.0), Color.blue],
                                startPoint: .leading,
                                endPoint: .trailing
                            )
                        )
                        .foregroundColor(.white)
                        .cornerRadius(16)
                        .shadow(color: Color.blue.opacity(0.45), radius: 12, x: 0, y: 6)
                    }
                    .accessibilityLabel("Continue – I consent to AI data processing")

                    // Secondary: Exit App (declines consent, terminates process)
                    // exit(0) is the only safe approach here — Apple accepts this for
                    // explicit, user-triggered exits when the app cannot function
                    // without consent.
                    Button(action: { exit(0) }) {
                        Text("Exit App")
                            .font(.system(size: 16, weight: .medium, design: .rounded))
                            .frame(maxWidth: .infinity)
                            .padding(.vertical, 15)
                            .background(Color.white.opacity(0.08))
                            .foregroundColor(Color.white.opacity(0.70))
                            .cornerRadius(16)
                            .overlay(
                                RoundedRectangle(cornerRadius: 16)
                                    .stroke(Color.white.opacity(0.15), lineWidth: 1)
                            )
                    }
                    .accessibilityLabel("Exit App – decline consent and close Collie")
                }
                .padding(.horizontal, 24)
                .padding(.bottom, 48)
                .padding(.top, 12)
                .offset(y: contentOffset)
                .opacity(contentOpacity)
            }
        }
        .onAppear(perform: animateIn)
    }

    // MARK: - Helpers

    private func animateIn() {
        withAnimation(.spring(response: 0.65, dampingFraction: 0.72).delay(0.1)) {
            logoScale = 1.0
            logoOpacity = 1.0
        }
        withAnimation(.easeOut(duration: 0.55).delay(0.35)) {
            contentOffset = 0
            contentOpacity = 1.0
        }
    }

    @ViewBuilder
    private func disclosureRow(icon: String, title: String, body: String) -> some View {
        HStack(alignment: .top, spacing: 14) {
            Image(systemName: icon)
                .font(.system(size: 20, weight: .medium))
                .foregroundColor(Color(red: 0.45, green: 0.70, blue: 1.0))
                .frame(width: 26, height: 26)
                .padding(.top, 1)

            VStack(alignment: .leading, spacing: 5) {
                Text(title)
                    .font(.system(size: 15, weight: .semibold, design: .rounded))
                    .foregroundColor(.white)

                Text(body)
                    .font(.system(size: 14, weight: .regular, design: .rounded))
                    .foregroundColor(Color.white.opacity(0.75))
                    .lineSpacing(4)
                    .fixedSize(horizontal: false, vertical: true)
            }
        }
    }
}

// MARK: - Preview
#Preview {
    AIConsentView(onAccept: { print("Accepted") })
}
