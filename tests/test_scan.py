import xml.etree.ElementTree as ET

from usc_report_mandates.scan import citation, is_mandate, scan, summarize

NS = 'xmlns="http://xml.house.gov/schemas/uslm/1.0"'

TITLE = f"""<uscDoc {NS}><main><title identifier="/us/usc/t99">
<section identifier="/us/usc/t99/s1">
  <heading>Annual report</heading>
  <subsection identifier="/us/usc/t99/s1/a">
    <content>Not later than March 1 of each year, the Secretary shall submit to the
    Committee on Finance of the Senate and the Committee on Ways and Means of the House
    of Representatives a report on the program.</content>
  </subsection>
  <subsection identifier="/us/usc/t99/s1/b">
    <content>The Secretary shall make each report under subsection (a) available to the
    public on the website of the Department.</content>
  </subsection>
</section>
<section identifier="/us/usc/t99/s2">
  <heading>Study</heading>
  <content>Not later than 2 years after the date of enactment, the Secretary shall
  submit to Congress a report on the study.</content>
</section>
<section identifier="/us/usc/t99/s3">
  <heading>State reports</heading>
  <content>Each State shall submit to the Secretary an annual report.</content>
</section>
<section identifier="/us/usc/t99/s4" status="repealed">
  <content>The Secretary shall submit to Congress an annual report.</content>
</section>
<section identifier="/us/usc/t99/s5">
  <heading>Amendments</heading>
  <content>Section 1 is amended by adding:
    <quotedContent><section identifier="/us/usc/t99/s1"><content>The Secretary shall
    submit to Congress a report each year.</content></section></quotedContent>
  </content>
  <notes type="uscNote">
    <note role="crossHeading" topic="statutoryNotes"><heading>Statutory Notes</heading></note>
    <note topic="miscellaneous"><heading>Report</heading>
      <p>The Administrator shall transmit to Congress a report annually on grants under this section.</p>
    </note>
    <note topic="miscellaneous"><heading>Termination of Reporting Requirements</heading>
      <p>For termination of the requirement to submit an annual report to Congress, see section 3003 of Pub. L. 104–66.</p>
    </note>
  </notes>
</section>
<section identifier="/us/usc/t99/s6">
  <content>The Library of Congress shall prepare a report for the Secretary.</content>
</section>
</title></main></uscDoc>"""


def run():
    return scan(ET.fromstring(TITLE))


def test_flags_recurring_report_to_named_committees():
    hits, _, _ = run()
    s1 = [h for h in hits if h.section == "/us/usc/t99/s1"]
    assert len(s1) == 1
    assert s1[0].where == "text"
    assert s1[0].recurring
    assert s1[0].publication_language is False


def test_flags_one_time_report_as_not_recurring():
    hits, _, _ = run()
    s2 = [h for h in hits if h.section == "/us/usc/t99/s2"]
    assert len(s2) == 1 and not s2[0].recurring


def test_ignores_reports_to_agencies_repealed_sections_and_quoted_amendments():
    hits, _, counts = run()
    flagged = {h.section for h in hits}
    assert "/us/usc/t99/s3" not in flagged
    assert "/us/usc/t99/s4" not in flagged
    assert not [h for h in hits if h.section == "/us/usc/t99/s5" and h.where == "text"]
    assert counts["sections_skipped_inactive"] == 1


def test_reads_statutory_notes_and_marks_sunset():
    hits, _, _ = run()
    notes = [h for h in hits if h.where == "note"]
    assert len(notes) == 1
    assert notes[0].section == "/us/usc/t99/s5"
    assert notes[0].scope == "note: Report"
    summary = summarize(hits, {})
    assert summary["sections_with_a_recurring_flag"] == 2
    assert summary["sections_with_a_recurring_flag_and_no_sunset_note"] == 1
    assert notes[0].sunset_note


def test_sunset_note_sets_flag_on_text_hits():
    xml = f"""<uscDoc {NS}><main><section identifier="/us/usc/t99/s7">
      <content>The Secretary shall submit to Congress an annual report.</content>
      <notes><note topic="miscellaneous"><p>see section 3003 of Pub. L. 104–66</p></note></notes>
    </section></main></uscDoc>"""
    hits, _, _ = scan(ET.fromstring(xml))
    assert hits[0].sunset_note


def test_noise_phrases_do_not_count_as_recipients():
    assert not is_mandate("The Library of Congress shall prepare a report for the Secretary.")
    assert is_mandate("The Secretary shall submit to Congress a report.")


def test_citation_format():
    assert citation("/us/usc/t42/s1395b-6") == "42 U.S.C. 1395b-6"


def test_nested_blocks_count_once():
    xml = f"""<uscDoc {NS}><main><section identifier="/us/usc/t99/s8">
      <content><p>The Secretary shall submit to Congress an annual report.</p></content>
      <notes>
        <note role="crossHeading" topic="statutoryNotes"><heading>Statutory Notes</heading></note>
        <note topic="miscellaneous"><heading>Study</heading>
          <p>Pub. L. 1-1 provided that: <quotedContent><section><content>The Comptroller
          General shall submit to Congress a report on the study.</content></section></quotedContent></p>
        </note>
      </notes>
    </section></main></uscDoc>"""
    hits, _, _ = scan(ET.fromstring(xml))
    assert [h.where for h in hits] == ["text", "note"]
    assert hits[1].text.startswith("The Comptroller General")


def test_recurrence_words_match_at_sentence_start():
    xml = f"""<uscDoc {NS}><main><section identifier="/us/usc/t99/s9">
      <content>Each fiscal year, the Secretary shall submit to Congress a report.</content>
    </section></main></uscDoc>"""
    hits, _, _ = scan(ET.fromstring(xml))
    assert hits[0].recurring


def test_plural_committees_count_as_recipients():
    assert is_mandate(
        "The Secretary shall submit to the Committees on Ways and Means and Energy and "
        "Commerce a report."
    )


def note_section(paragraph: str) -> str:
    return f"""<uscDoc {NS}><main><section identifier="/us/usc/t99/s10">
      <content>Grants.</content>
      <notes>
        <note role="crossHeading" topic="statutoryNotes"><heading>Statutory Notes</heading></note>
        <note topic="miscellaneous"><heading>Reports</heading><p>{paragraph}</p></note>
      </notes>
    </section></main></uscDoc>"""


def test_candidate_inside_kept_hit_is_left_out():
    xml = note_section(
        "Pub. L. 1-1 provided that the Secretary shall submit the following: <quotedContent>"
        "<section><content>each year, to the Committee on Finance, a report on the program."
        "</content></section></quotedContent>"
    )
    hits, candidates, _ = scan(ET.fromstring(xml))
    assert len(hits) == 1 and hits[0].text.startswith("Pub. L. 1-1")
    assert candidates == []


def test_candidate_beside_inner_hit_is_kept():
    xml = note_section(
        "Pub. L. 2-2 provided that: <quotedContent><section>"
        "<content>The Secretary shall submit to Congress a report.</content>"
        "<content>The report to Congress shall cover grants.</content>"
        "</section></quotedContent>"
    )
    hits, candidates, _ = scan(ET.fromstring(xml))
    assert [h.text for h in hits] == ["The Secretary shall submit to Congress a report."]
    assert [c["text"] for c in candidates] == ["The report to Congress shall cover grants."]
