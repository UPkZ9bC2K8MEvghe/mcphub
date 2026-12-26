from mcphub.servers import global_clinical as c

STUDY = {
    "protocolSection": {
        "identificationModule": {"nctId": "NCT00000001", "briefTitle": "A Study of Drug X"},
        "statusModule": {"overallStatus": "RECRUITING", "startDateStruct": {"date": "2024-01-01"},
                         "completionDateStruct": {"date": "2026-01-01"}},
        "sponsorCollaboratorsModule": {"leadSponsor": {"name": "Example Sponsor"}},
        "conditionsModule": {"conditions": ["Melanoma"]},
        "designModule": {"phases": ["PHASE2"], "enrollmentInfo": {"count": 120}},
        "armsInterventionsModule": {"interventions": [{"name": "Drug X"}, {"name": "Placebo"}]},
        "contactsLocationsModule": {"locations": [{"country": "China"}, {"country": "United States"},
                                                   {"country": "China"}]},
    }
}


def test_norm_study():
    n = c._norm_study(STUDY)
    assert n["nct_id"] == "NCT00000001"
    assert n["phases"] == ["PHASE2"] and n["enrollment"] == 120
    assert n["interventions"] == ["Drug X", "Placebo"]
    assert n["countries"] == ["China", "United States"]


def test_search_trials_mocked(monkeypatch):
    monkeypatch.setattr(c, "get_json", lambda *a, **k: {"studies": [STUDY]})
    r = c.search_trials(condition="melanoma", limit=5)
    assert r["ok"] and r["data"]["returned"] == 1
    r2 = c.search_trials(condition="melanoma", country="China")
    assert r2["data"]["returned"] == 1
    r3 = c.search_trials(condition="melanoma", country="Japan")
    assert r3["data"]["returned"] == 0


def test_trial_landscape_mocked(monkeypatch):
    monkeypatch.setattr(c, "get_json", lambda *a, **k: {"studies": [STUDY, STUDY]})
    r = c.trial_landscape("melanoma")
    assert r["ok"] and r["data"]["total_scanned"] == 2
    assert r["data"]["by_status"][0]["key"] == "RECRUITING"
    assert r["data"]["top_sponsors"][0]["key"] == "Example Sponsor"


def test_drug_approvals_mocked(monkeypatch):
    fake = {
        "results": [{
            "application_number": "BLA125514", "sponsor_name": "MERCK SHARP & DOHME",
            "openfda": {"brand_name": ["KEYTRUDA"], "generic_name": ["PEMBROLIZUMAB"]},
            "products": [{"brand_name": "KEYTRUDA", "dosage_form": "INJECTABLE", "route": "INTRAVENOUS", "marketing_status": "Prescription"}],
            "submissions": [{"submission_type": "SUPPL", "submission_status": "AP", "submission_status_date": "20230126"}],
        }],
        "meta": {"last_updated": "2026-12-22", "disclaimer": "test"},
    }
    monkeypatch.setattr(c, "get_json", lambda *a, **k: fake)
    r = c.drug_approvals("Keytruda")
    assert r["ok"] and r["data"]["items"][0]["brand_names"] == ["KEYTRUDA"]
    assert r["data"]["items"][0]["latest_submission"]["status"] == "AP"
