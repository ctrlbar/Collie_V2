import SwiftUI

struct MajorCategorySelectionView: View {
    @Binding var selectedCategory: String?
    @Binding var selectedMajor: String?
    
    let categories = [
        "STEM",
        "Social Sciences & Humanities",
        "Business & Economics",
        "Arts & Communication",
        "Health & Medical",
        "Education"
    ]
    
    let majorsByCategory: [String: [String]] = [
        "STEM": ["Computer Science", "Engineering", "Biology", "Mathematics", "Physics", "Data Science and Analytics", "Cybersecurity", "Astronomy", "Biochemistry", "Biomedical Engineering", "Chemistry", "Computer Engineering", "Statistics"],
        "Social Sciences & Humanities": ["Psychology", "Sociology", "Political Science", "English Literature", "History", "Anthropology", "Cognitive Science", "Criminology", "Geography", "Linguistics", "Philosophy", "Public Policy", "Social Work"],
        "Business & Economics": ["Accounting", "Finance", "Marketing", "International Business", "Economics", "Business Administration", "Management Information and Services", "Real Estate", "Digital Marketing"],
        "Arts & Communication": ["Fine Arts", "Graphic Design", "Film and Media Studies", "Journalism", "Communication Studies", "Music", "Public Relations", "Architecture"],
        "Health & Medical": ["Nursing", "Premedical Studies", "Pharmacy", "Physical Therapy", "Public Health", "Human Biology", "Nutrition", "Physiology"],
        "Education": ["Elementary Education", "Secondary Education", "Special Education", "Early Childhood Education", "Physical Education", "Human Services", "Human Resources"]
    ]
    
    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 12) {
                Text("Select Your Major")
                    .font(.title2)
                    .bold()
                    .padding(.bottom, 8)
                
                ForEach(categories, id: \.self) { category in
                    VStack(alignment: .leading, spacing: 6) {
                        Button(action: {
                            withAnimation {
                                if selectedCategory == category {
                                    // Collapse if tapped again
                                    selectedCategory = nil
                                    selectedMajor = nil
                                } else {
                                    // Expand this category and clear previous major
                                    selectedCategory = category
                                    selectedMajor = nil
                                }
                            }
                        }) {
                            HStack {
                                Text(category)
                                    .bold()
                                    .foregroundColor(.primary)
                                Spacer()
                                Image(systemName: selectedCategory == category ? "chevron.down" : "chevron.right")
                                    .foregroundColor(.blue)
                            }
                            .padding()
                            .background(Color.gray.opacity(0.1))
                            .cornerRadius(8)
                        }
                        
                        // Show majors dropdown only if this category is selected
                        if selectedCategory == category {
                            VStack(alignment: .leading, spacing: 4) {
                                ForEach(majorsByCategory[category] ?? [], id: \.self) { major in
                                    Button(action: {
                                        selectedMajor = major
                                        print("major selected: " , major)
                                    }) {
                                        HStack {
                                            Text(major)
                                                .foregroundColor(.primary)
                                            Spacer()
                                            if selectedMajor == major {
                                                Image(systemName: "checkmark")
                                                    .foregroundColor(.blue)
                                            }
                                        }
                                        .padding(.horizontal)
                                        .padding(.vertical, 6)
                                    }
                                    .background(Color.gray.opacity(0.05))
                                    .cornerRadius(6)
                                }
                            }
                            .padding(.leading, 20)
                            .transition(.opacity.combined(with: .move(edge: .top)))
                        }
                    }
                }
            }
            .padding()
        }
    }
}
