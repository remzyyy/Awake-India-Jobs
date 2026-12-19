"""The offline resume reader must not take the contact row (email, phone, links, icon-font names) as the headline."""
from app.ai import parse_resume


def test_headline_skips_contact_row_and_icon_names():
    text = ("Ram Singh\nram@gmail.com /phone-alt +91-7428842647 /linkedin-in Ram-Singh /github ramsingh /code LeetCode\n"
            "Machine Learning Engineer\nBuilt computer vision models with Python and PyTorch.\n")
    r = parse_resume(text)
    assert r["name"] == "Ram Singh" and r["headline"] == "Machine Learning Engineer"
    assert "phone-alt" not in r["summary"] and "linkedin" not in r["summary"]
    assert r["phone"].endswith("7428842647") and r["email"] == "ram@gmail.com"


def test_headline_right_under_the_name_still_works():
    r = parse_resume("Asha Rao\nData Analyst\nPune | asha@x.com\n3 years building dashboards in Power BI.")
    assert r["headline"] == "Data Analyst" and r["summary"] == "3 years building dashboards in Power BI."
