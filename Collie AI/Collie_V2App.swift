//
//  Collie_V2App.swift
//  Collie_V2
//
//  Created by user on 6/17/25.
//
//  PRIVACY COMPLIANCE: Apple App Store Review Guidelines 5.1.1(i) and 5.1.2(i)
//
//  Collie transmits user-entered data (GPA, SAT/ACT scores, intended major,
//  extracurricular activities, target colleges, chat messages, and any other
//  text the user enters) to OpenAI via our backend in order to generate AI
//  college advising responses.
//
//  Apple requires that:
//    5.1.1(i): Apps must provide a privacy policy disclosing how data is collected
//              and used. Users must be notified before any data collection begins.
//    5.1.2(i): Permission must be obtained before collecting or transmitting data.
//
//  PRIMARY ENFORCEMENT LAYER:
//    - On first launch, a fullScreenCover presents AIConsentView.
//    - interactiveDismissDisabled(true) prevents the user from swiping away.
//    - The cover's isPresented binding is driven by @AppStorage("hasAcceptedAIConsent").
//    - No AI network call can be triggered by any view while this cover is showing
//      because ContentView is rendered beneath it and cannot receive touches.
//    - When the user taps "Continue", hasAcceptedAIConsent is set to true in
//      UserDefaults, collapsing the cover permanently.
//    - If the user taps "Exit App", exit(0) terminates the process immediately.
//
//  SECONDARY ENFORCEMENT LAYERS (defense-in-depth):
//    - AdmissionChancesVIew, ResultView, and GPTChatView each independently
//      check @AppStorage("hasAcceptedAIConsent") before calling any AI function.
//    - sendUserMessage() in GPTChatView has a hard guard at the call site.
//

import SwiftUI

@main
struct Collie_V2App: App {

    // MARK: - Privacy persistence (Apple 5.1.1(i) / 5.1.2(i))
    // Defaults to false (not consented). Set to true only when the user
    // explicitly taps "Continue" in AIConsentView.
    @AppStorage("hasAcceptedAIConsent") private var hasAcceptedAIConsent = false

    var body: some Scene {
        WindowGroup {
            ContentView()
                // Present the consent disclosure before any AI feature is accessible.
                .fullScreenCover(isPresented: Binding(
                    get: { !hasAcceptedAIConsent },
                    set: { _ in }   // SwiftUI may attempt set(false) on dismiss gestures;
                                    // no-op here because onAccept drives the flag directly.
                                    // interactiveDismissDisabled(true) below prevents
                                    // any user-initiated swipe dismiss.
                )) {
                    AIConsentView {
                        // Grant consent — collapses this cover permanently.
                        hasAcceptedAIConsent = true
                    }
                    // Prevent swipe-to-dismiss: the user must tap a button.
                    // This ensures no AI call can occur without explicit consent.
                    .interactiveDismissDisabled(true)
                }
        }
    }
}

