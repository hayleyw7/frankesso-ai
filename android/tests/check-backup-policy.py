"""Check Android privacy defaults before building the APK."""
from pathlib import Path
from xml.etree import ElementTree as ET

main = Path(__file__).resolve().parents[1] / "app/src/main"
android = "{http://schemas.android.com/apk/res/android}"
manifest = ET.parse(main / "AndroidManifest.xml").getroot()
application = manifest.find("application")
assert application is not None
assert application.get(f"{android}allowBackup") == "false"
assert application.get(f"{android}usesCleartextTraffic") == "false"
assert application.get(f"{android}dataExtractionRules") == "@xml/data_extraction_rules"
assert not any(element.tag.startswith("uses-permission") for element in manifest)

domains = {
    "root", "file", "database", "sharedpref", "external",
    "device_root", "device_file", "device_database", "device_sharedpref",
}
rules = ET.parse(main / "res/xml/data_extraction_rules.xml").getroot()
assert rules.tag == "data-extraction-rules"
for mode in ("cloud-backup", "device-transfer"):
    section = rules.find(mode)
    assert section is not None, f"Missing {mode} exclusions"
    assert not section.findall("include"), f"Unexpected {mode} allowlist"
    assert {
        entry.get("domain") for entry in section.findall("exclude")
        if entry.get("path") == "."
    } == domains, f"Incomplete {mode} exclusions"

print("Android privacy defaults verified.")
