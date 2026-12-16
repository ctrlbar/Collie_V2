"""Tests for pipeline.match: turning CollegeData keys into Scorecard IDs.

The schools below are real College Scorecard entries (names, states, IDs as
of 2026-12). Several are cases the old name search got wrong.
"""

import pytest

from pipeline.match import Matcher, ScorecardSchool, normalize, parse_collegedata_key

SCHOOLS = [
    ScorecardSchool(236948, "University of Washington-Seattle Campus", "Seattle", "WA", size=36000),
    ScorecardSchool(377555, "University of Washington-Bothell Campus", "Bothell", "WA", size=6000),
    ScorecardSchool(377564, "University of Washington-Tacoma Campus", "Tacoma", "WA", size=5000),
    ScorecardSchool(237011, "Western Washington University", "Bellingham", "WA", size=14000),
    ScorecardSchool(204024, "Miami University-Oxford", "Oxford", "OH", size=17000),
    ScorecardSchool(204060, "Miami University-Hamilton", "Hamilton", "OH", size=3000),
    ScorecardSchool(135726, "University of Miami", "Coral Gables", "FL", size=12000),
    ScorecardSchool(130590, "Trinity College", "Hartford", "CT", size=2200),
    ScorecardSchool(145992, "Trinity College of Nursing & Health Sciences", "Rock Island", "IL", size=150),
    ScorecardSchool(170976, "University of Michigan-Ann Arbor", "Ann Arbor", "MI", size=33000),
    ScorecardSchool(171137, "University of Michigan-Dearborn", "Dearborn", "MI", size=6000),
    ScorecardSchool(190150, "Columbia University in the City of New York", "New York", "NY", size=9000),
    ScorecardSchool(243744, "Stanford University", "Stanford", "CA", size=7800),
    ScorecardSchool(145637, "University of Illinois Urbana-Champaign", "Champaign", "IL",
                    aliases=("UIUC",), size=35000),
    ScorecardSchool(173160, "Bethel University", "Saint Paul", "MN", size=3000),
    ScorecardSchool(219718, "Bethel University", "McKenzie", "TN", size=4000),
    ScorecardSchool(150172, "Bethel University", "Mishawaka", "IN", size=1200),
    ScorecardSchool(154235, "Saint Ambrose University", "Davenport", "IA", size=2500),
    ScorecardSchool(210669, "Washington & Jefferson College", "Washington", "PA", size=1100),
    # Cases found by checking the first real build (2026-12-16):
    ScorecardSchool(131876, "Trinity Washington University", "Washington", "DC",
                    aliases=("Trinity College, Washington, D.C.",), size=1400),
    ScorecardSchool(159391, "Louisiana State University and Agricultural & Mechanical College", "Baton Rouge",
                    "LA", aliases=("Louisiana State University", "LSU"), size=30594),
    ScorecardSchool(159407, "Louisiana State University-Eunice", "Eunice", "LA", size=2826),
    ScorecardSchool(159416, "Louisiana State University-Shreveport", "Shreveport", "LA", size=2153),
    ScorecardSchool(104151, "Arizona State University Campus Immersion", "Tempe", "AZ",
                    aliases=("ASU Tempe",), size=64674),
    ScorecardSchool(483124, "Arizona State University Digital Immersion", "Scottsdale", "AZ", size=53782),
    ScorecardSchool(10415101, "Arizona State University-West Valley", "Glendale", "AZ"),
    ScorecardSchool(135081, "Keiser University-Ft Lauderdale", "Fort Lauderdale", "FL", size=17678),
    ScorecardSchool(13508109, "Keiser University-Tampa", "Tampa", "FL"),
    ScorecardSchool(176947, "Central Methodist University-College of Liberal Arts and Sciences", "Fayette", "MO",
                    size=1040),
    ScorecardSchool(445267, "Central Methodist University-College of Graduate and Extended Studies", "Fayette",
                    "MO", size=2092),
    ScorecardSchool(214829, "Pennsylvania State University-Penn State York", "York", "PA", size=668),
    ScorecardSchool(236939, "Washington State University", "Pullman", "WA", size=21099),
    ScorecardSchool(23693902, "Washington State University-Spokane", "Spokane", "WA"),
    ScorecardSchool(23693905, "Washington State University - Global Campus", "Pullman", "WA"),
    ScorecardSchool(204857, "Ohio University-Main Campus", "Athens", "OH", size=17000),
    ScorecardSchool(196167, "SUNY College at Geneseo", "Geneseo", "NY", size=4000),
    ScorecardSchool(190549, "CUNY Brooklyn College", "Brooklyn", "NY", size=14000),
    ScorecardSchool(187444, "William Paterson University of New Jersey", "Wayne", "NJ", size=6614),
    ScorecardSchool(172608, "Walsh College", "Troy", "MI", aliases=("Walsh",), size=445),
    ScorecardSchool(206437, "Walsh University", "North Canton", "OH", aliases=("Walsh College",), size=1390),
]


@pytest.fixture
def matcher():
    return Matcher(SCHOOLS)


# --- The cases that went wrong before ----------------------------------------

def test_university_of_washington_is_seattle_not_western(matcher):
    m = matcher.match("university of washington (University-of-Washington)")
    assert m.school_id == 236948
    assert m.method == "campus-largest"
    assert m.needs_review


def test_university_of_washington_bothell_is_bothell(matcher):
    assert matcher.match("university of washington bothell (University-of-Washington-Bothell)").school_id == 377555


def test_miami_university_is_oxford_ohio(matcher):
    assert matcher.match("miami university (Miami-University)").school_id == 204024


def test_trinity_college_is_hartford_not_nursing_school(matcher):
    m = matcher.match("trinity college (Trinity-College)")
    assert (m.school_id, m.method) == (130590, "exact")


def test_university_of_michigan_is_ann_arbor(matcher):
    assert matcher.match("university of michigan (University-of-Michigan)").school_id == 170976


# --- Exact matches -----------------------------------------------------------

def test_exact_name(matcher):
    m = matcher.match("stanford university (Stanford-University)")
    assert (m.school_id, m.method, m.needs_review) == (243744, "exact", False)


def test_hyphen_in_real_name_still_exact(matcher):
    m = matcher.match("university of illinois urbana-champaign (University-of-Illinois-Urbana-Champaign)")
    assert (m.school_id, m.method) == (145637, "exact")


def test_ampersand_and_saint_spellings(matcher):
    assert matcher.match("washington and jefferson college (Washington-Jefferson-College)").school_id == 210669
    assert matcher.match("st. ambrose university (St-Ambrose-University)").school_id == 154235


# --- Same name, different states ---------------------------------------------

@pytest.mark.parametrize(
    ("key", "school_id"),
    [
        ("bethel university (Bethel-University-St-Paul-MN)", 173160),
        ("bethel university (Bethel-University-McKenzie-TN)", 219718),
        ("bethel university (in) (Bethel-University-IN)", 150172),
    ],
)
def test_state_in_key_picks_the_right_bethel(matcher, key, school_id):
    assert matcher.match(key).school_id == school_id


def test_same_name_without_state_is_left_for_review(matcher):
    m = matcher.match("bethel university (Bethel-University)")
    assert m.school_id is None
    assert m.method == "ambiguous"
    assert m.needs_review


# --- Fuzzy and no match ------------------------------------------------------

def test_close_spelling_matches_when_one_clear_winner(matcher):
    m = matcher.match("colombia university in the city of new york (Columbia)")  # misspelled
    assert (m.school_id, m.method) == (190150, "fuzzy")
    assert m.needs_review


def test_short_name_matches_longer_official_name_but_is_reviewed(matcher):
    # "columbia university" is the start of "Columbia University in the City of New York".
    m = matcher.match("columbia university (Columbia-University)")
    assert (m.school_id, m.method) == (190150, "prefix")
    assert m.needs_review


# --- Cases found by checking the first real build ----------------------------

def test_official_name_beats_another_schools_nickname(matcher):
    # Walsh University lists "Walsh College" as another name; Walsh College is the real one.
    assert matcher.match("walsh college (Walsh-College)").school_id == 172608


def test_nickname_with_commas_is_not_split_apart(matcher):
    # "Trinity College, Washington, D.C." must not become a nickname "Trinity College".
    m = matcher.match("trinity college (Trinity-College)")
    assert (m.school_id, m.method) == (130590, "exact")


def test_main_campus_found_through_its_nickname(matcher):
    m = matcher.match("louisiana state university (Louisiana-State-University)")
    assert (m.school_id, m.method) == (159391, "alias")


def test_online_division_is_not_picked_as_main_campus(matcher):
    assert matcher.match("arizona state university (Arizona-State-University)").school_id == 104151
    assert matcher.match("central methodist university (Central-Methodist-University)").school_id == 176947


def test_campus_named_in_link_is_used(matcher):
    m = matcher.match("keiser university (Keiser-University-Tampa-FL)")
    assert (m.school_id, m.method) == (13508109, "campus")


def test_campus_part_of_official_name(matcher):
    m = matcher.match("penn state york (Penn-State-York)")
    assert (m.school_id, m.method) == (214829, "campus")


def test_name_plus_city(matcher):
    m = matcher.match("washington state university-pullman (Washington-State-University-Pullman)")
    assert (m.school_id, m.method) == (236939, "campus")


def test_main_campus_named_by_its_town(matcher):
    m = matcher.match("ohio university-athens (Ohio-University-Athens)")
    assert (m.school_id, m.method) == (204857, "campus")


@pytest.mark.parametrize(
    ("key", "school_id"),
    [
        ("state university of new york college at geneseo (State-University-of-New-York-College-at-Geneseo)",
         196167),
        ("brooklyn college (city university of new york) (Brooklyn-College-City-University-of-New-York)", 190549),
    ],
)
def test_suny_and_cuny_spellings(matcher, key, school_id):
    assert matcher.match(key).school_id == school_id


def test_split_aliases_keeps_commas_inside_names():
    from pipeline.match import split_aliases

    assert split_aliases("Trinity College, Washington, D.C.") == ("Trinity College, Washington, D.C.",)
    assert split_aliases("Louisiana State University|LSU") == ("Louisiana State University", "LSU")
    assert split_aliases("LSUHSC; LSU Medical Center") == ("LSUHSC", "LSU Medical Center")
    assert split_aliases(None) == ()


def test_unknown_college_is_unmatched(matcher):
    m = matcher.match("hogwarts school of witchcraft (Hogwarts)")
    assert m.school_id is None
    assert m.method == "none"


def test_override_wins(matcher):
    overridden = Matcher(SCHOOLS, {"columbia university (Columbia-University)": 190150})
    m = overridden.match("columbia university (Columbia-University)")
    assert (m.school_id, m.method, m.needs_review) == (190150, "override", False)


# --- Name helpers ------------------------------------------------------------

@pytest.mark.parametrize(
    ("key", "expected"),
    [
        ("stanford university (Stanford-University)", ("stanford university", None)),
        ("bethel university (Bethel-University-McKenzie-TN)", ("bethel university", "TN")),
        ("bethel college (ks) (Bethel-College-KS)", ("bethel college", "KS")),
        ("baruch college (city university of new york) (Baruch-College-City-University-of-New-York)",
         ("baruch college (city university of new york)", None)),
        ("university of washington (University-of-Washington)", ("university of washington", None)),
    ],
)
def test_parse_collegedata_key(key, expected):
    assert parse_collegedata_key(key) == expected


def test_normalize():
    assert normalize("The University of Washington-Seattle Campus") == "university of washington seattle"
    assert normalize("Saint Mary's College") == normalize("St. Marys College")
    assert normalize("Texas A&M University") == "texas a and m university"
    assert normalize("State University of New York at Fredonia") == normalize("SUNY at Fredonia") == "suny fredonia"
    assert normalize("Queens College (City University of New York)") == "cuny queens college"
