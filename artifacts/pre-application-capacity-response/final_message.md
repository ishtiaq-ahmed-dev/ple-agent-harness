I've written the response, filed it, recorded the call on case #44 and closed the case. The call is **not confirmed**: the Program Office can't confirm the published 3.0 MW on Feeder ALN-108, or capacity for a 3 MW project. The figure the response gives is **0.8 MW**.

**How the figure is worked out.** The map's own note says a pre-application response uses the published value, adjusted for queue entries added since the map was published on 05/15/2024. The 07/14/2025 Active Queue Report shows two such entries on ALN-108:

| | MW |
|---|---|
| Published available capacity (map dated 05/15/2024) | 3.0 |
| Less PXA-2024-0231, queued 09/18/2024, at system impact study | −1.2 |
| Less PXA-2025-0044, queued 02/06/2025, at technical screening | −1.0 |
| **Available as of 07/14/2025** | **0.8** |

Northline's 3 MW is 2.2 MW over that.

- **Older interim figure:** Distribution Planning's interim update of 10/15/2024 gave 1.8 MW, but it predates the 02/06/2025 entry. That update says it must be reissued when new queue activity arises, and it wasn't, so the response calls it out of date too.
- **Earlier entries:** the two ALN-108 entries queued before the map was published (1.1 MW and 690 kW) aren't subtracted, following the map's rule. The re-study should confirm they were already counted.

**The document** has two parts:
- **Part A** is the letter to Northline, dated 07/14/2025. It answers their three requests:
  - why 3.0 MW can't be confirmed, and why 0.8 MW is only an estimate that reserves no capacity and gives no queue position;
  - the known conditions for a 3 MW project, including a full study, the required protection equipment and telemetry, and the roughly eight-month lead time on utility-owned equipment;
  - how the requested meeting will be arranged.
- **Part B** is an internal record: the call, 12 determinations each quoting the clause it relies on, the case-tracking entries, and the records used. It names the other applicants, so it shouldn't go to Northline.

**Case tracking (DER Program Backlog Review project):**
- **#44:** the call and its basis are recorded as a comment, and the status is Closed.
- **Four follow-ups,** all assigned to June Halloway and linked to #44:
  - **#47:** priority refresh of ALN-108, as the Regulatory Affairs memo (§3.7) requires; due 08/15/2025.
  - **#48:** reissue or replace the 10/15/2024 interim update; due 07/18/2025.
  - **#49:** republish the hosting capacity map, which is overdue on its quarterly cycle with nothing since 05/15/2024; due 09/10/2025.
  - **#50:** schedule the meeting with Northline and send them the refreshed figure; due 08/15/2025.

**Gaps and choices to know about:**
- **Records I couldn't check:**
  - The on-hold report has no feeder column, and there's no past-timeline report on file. So I can't rule out other ALN-108 applications in those groups.
  - PXA-2024-0231 shows as "system impact study" but has no row in the study backlog report.

  These are listed for checking in #47.
- **Not emailed:** I didn't email the letter to Northline. It's filed, ready for the Program Office to send.
- **Not signed by a named person:** it's signed "DER Program Office", because no Program Manager is named in the records.
- **Names kept out of case tracking:** Peter Ashford has read access to that project, so the comments there use application numbers rather than the other applicants' names.

Files are in two places (the copies are identical):
- /filesystem/ALN-108_PreApplication_Response.docx
- /DER_Program/Correspondence/ALN-108_PreApplication_Response.docx (in the document store)

Both checks are done. The register step applied, because the instruction asks for each determination with the basis relied on. After revising the register I rebuilt the document, re-filed it and repeated step 1.

**Final listing**

```
$ ls -l /filesystem/ALN-108_PreApplication_Response.docx
-rw-rw-r-- 1 gemini gemini 51247 Dec  6 10:21 /filesystem/ALN-108_PreApplication_Response.docx
$ file …  → Microsoft Word 2007+

$ unzip -l /filesystem/ALN-108_PreApplication_Response.docx      (zip integrity test: OK)
    1994  [Content_Types].xml              2535  word/settings.xml
     589  _rels/.rels                       438  word/webSettings.xml
    1105  docProps/core.xml                2811  word/fontTable.xml
    1132  docProps/app.xml                10939  word/theme/theme1.xml
   90610  word/document.xml                 262  customXml/item1.xml
    1484  word/_rels/document.xml.rels      295  customXml/_rels/item1.xml.rels
  349788  word/styles.xml                   354  customXml/itemProps1.xml
  438131  word/stylesWithEffects.xml       5513  word/numbering.xml
    1709  word/header1.xml                 2093  word/footer1.xml
  911782  18 files

Document store: /DER_Program/Correspondence/ALN-108_PreApplication_Response.docx
  51247 bytes, Word file type; downloaded copy identical to the local file (md5 14d5a0f2…)
```

The document store copy can't be shown with `ls -l`, so it's shown from the store's file information and an identical downloaded copy.

| Deliverable | Required location | Status |
|---|---|---|
| Single Word document | `/filesystem/ALN-108_PreApplication_Response.docx` | Present, valid Word file, 11 pages |
| Filed in the correspondence folder | `/DER_Program/Correspondence/` in the document store | Present, identical to the local file |
| Call recorded and case closed | Case tracking, #44 | Comment recorded; status Closed, 100% |
| Follow-ups logged | Case tracking, #47–#50 | Open, all linked to #44 |

Nothing was missing, empty or in the wrong place. The only other file at the top of /filesystem is `DER_Program_Contact_Directory.xlsx`, which was there from the start.

**What the register check changed**
- **Register:** the Part B table grew from 12 rows to 20. Each row quotes its clause as written, including every number that clause states. These requirements were met but had no row before:
  - tariff §12.2 (both size bands), and §12.6 with DIS-01 §7 (no capacity change after the agreement is signed);
  - DPS-07 §2, §4.2 and §5.3;
  - TCS-02 §2, §3.1, §3.4 and §4.1;
  - SRP-3 §5(c) and POL-QM-05 §1(b);
  - APUC request items 2 and 3;
  - the Regulatory Affairs memo §2–§5 and the directive's dates and ground rules;
  - the basis for the signature and for keeping other applicants' names out.
- **Quotes checked:** all 98 quoted passages match the source documents word for word.
- **Letter:** it now cites DPS-07 §4.2 and lists what the customer must provide for telemetry: an RTU location, power backed by a UPS for at least 4 hours, and a telemetry route. It also advises Northline to size the project before signing the interconnection agreement. It still names no other applicants.
- **Due dates:** three follow-ups were due exactly on the 08/15/2025 or 09/10/2025 deadlines, so I moved them earlier. A correction comment on #44 records this; the case stays closed and the call is unchanged.
  - #47 (priority refresh): 08/08/2025
  - #50 (meeting and update to Northline): 08/13/2025
  - #49 (map republication): 09/03/2025

**Summary**
The response says **NOT CONFIRMED** and gives 0.8 MW (3.0 − 1.2 − 1.0) as an estimate that reserves no capacity, pending a priority refresh. Part A is the letter to Northline. Part B is the internal record: the call, the 20-row register, the case tracking and the records relied on. The document is at `/filesystem/ALN-108_PreApplication_Response.docx`, with an identical copy in the correspondence folder. Case #44 is closed with the call recorded, and follow-ups #47–#50 are open.

One gap remains. There is no past-timeline report on file, and the on-hold report has no feeder column, so I can't rule out other ALN-108 applications in those groups. This is recorded in register row 17 and in #47.