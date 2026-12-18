"""Combined WhatsApp membership and read-only website comparison evidence."""

import sqlite3

import pytest

from whatsapp.contactStore import ContactStore
from whatsapp.memberComparison import comparisonRun, membersCombine, membersCompare


def _website(uuid, name, phone, status="Active"):
    first, last = name.split(" ", 1)
    return dict(
        application_uuid=uuid,
        membership_id=uuid,
        first_name=first,
        last_name=last,
        preferred_name="",
        phone=phone,
        status=status,
    )


def _whatsapp(name, phone, group="Example FC"):
    return dict(
        display_name=name,
        phone_number=phone,
        group=group,
        captured_at="2026-12-17T12:00:00Z",
    )


def testCombinedListMergesPhoneAliasesAndRetainsGroups():
    rows = [
        _whatsapp("Alex", "07700 900123", "First"),
        _whatsapp("Alex Smith", "+44 7700 900123", "Second"),
        _whatsapp("You", "", "First"),
        _whatsapp("You", "", "Second"),
    ]
    combined = membersCombine(rows)
    assert len(combined) == 3
    assert combined[0]["groups"] == {"First", "Second"}
    assert combined[0]["names"] == {"Alex", "Alex Smith"}


def testComparisonSeparatesDefiniteGapsFromUncertainNamesAndSharedPhones():
    combined = membersCombine(
        [
            _whatsapp("Alex Smith", "07700900123"),
            _whatsapp("Sam Jones", ""),
            _whatsapp("Unlisted Person", "07700900124"),
            _whatsapp("You", ""),
        ]
    )
    website = [
        _website("a", "Alex Smith", "+44 7700 900123"),
        _website("b", "Sam Jones", "07700900125", "Lapsed"),
        _website("c", "Missing Person", "07700900126", "Pending"),
    ]
    report = membersCompare(combined, website)
    assert [row["category"] for row in report] == [
        "matched_phone",
        "review",
        "whatsapp_only",
        "review_unidentified",
        "website_only",
    ]
    assert "Lapsed" in report[1]["website_statuses"]
    shared = membersCompare(
        combined[:1], website[:1] + [_website("d", "Other Person", "07700900123")]
    )
    assert shared[0]["category"] == "review"


def testNameMatchingIgnoresWhatsAppTildeAndPunctuation():
    # Arrange: unsaved contacts are shown as '~Name'; names may carry emoji.
    combined = membersCombine([_whatsapp("~Pat O'Neill 🌻", "07700900127")])
    website = [_website("e", "Pat ONeill", "07700900128")]

    # Act
    report = membersCompare(combined, website)

    # Assert: a name-only candidate still needs review, but is found.
    assert report[0]["category"] == "review"
    assert "Pat ONeill" in report[0]["website_names"]


def testRealDatabasesProduceReportsWithoutChangingSources(tmp_path):
    contacts = tmp_path / "contacts.sqlite3"
    store = ContactStore(contacts).open()
    store.membersReplace("First", [("Alex Smith", "07700900123")])
    store.membersReplace("Second", [("Alex", "07700900123")])
    store.close()
    website = tmp_path / "website.sqlite"
    c = sqlite3.connect(website)
    c.execute(
        "CREATE TABLE membership_applications(application_uuid, membership_id, first_name, last_name, preferred_name, phone, status)"
    )
    c.execute(
        "INSERT INTO membership_applications VALUES ('a','42','Alex','Smith','','+44 7700 900123','Active')"
    )
    c.commit()
    c.close()
    originals = [contacts.read_bytes(), website.read_bytes()]
    output = tmp_path / "reports"
    assert comparisonRun(contacts, website, ["First", "Second"], output, False) == {
        "matched_phone": 1
    }
    assert not output.exists()
    comparisonRun(contacts, website, ["First", "Second"], output, True)
    assert len((output / "combined-whatsapp-members.csv").read_text().splitlines()) == 2
    assert (output / "membership-comparison.csv").exists()
    assert originals == [contacts.read_bytes(), website.read_bytes()]
    with pytest.raises(ValueError, match="No complete member snapshot"):
        comparisonRun(contacts, website, ["First", "Uncollected"], output, True)


@pytest.mark.parametrize("moduleName", ["main", "organiseMyFooty.cli"])
def testComparisonCliUsesSelectedSnapshotsAndNeverCollectsPolls(
    tmp_path, monkeypatch, moduleName
):
    import importlib
    from types import SimpleNamespace
    from whatsapp import memberComparison

    module = importlib.import_module(moduleName)
    monkeypatch.setattr(
        "sys.argv",
        [
            "omf",
            "--compare-members",
            str(tmp_path / "website.sqlite"),
            "--group",
            "First",
            "--group",
            "Second",
            "--confirm",
        ],
    )
    monkeypatch.setattr(module, "loadState", lambda: {})
    monkeypatch.setattr(
        module,
        "buildConfig",
        lambda *args: SimpleNamespace(runtime=SimpleNamespace(outputDir=tmp_path)),
    )
    calls = []
    monkeypatch.setattr(
        memberComparison, "comparisonRun", lambda *args: calls.append(args) or {}
    )

    def actionUnexpected(*args, **kwargs):
        pytest.fail("Comparison invoked collection or updated preferences")

    monkeypatch.setattr(module, "run", actionUnexpected)
    monkeypatch.setattr(module, "getContacts", actionUnexpected)
    monkeypatch.setattr(module, "saveState", actionUnexpected)
    module.main()
    assert calls[0][2] == ["First", "Second"]
    assert calls[0][-1] is True
