Before finalizing the remedy, I'll check how the Wintbrook and Prairie Corridor ISAs arrange isolation before PTO, and whether the RTU stays powered there.

PTO cannot issue on 08/04/2025 on the record as it stands at 07/14/2025, so the memo tells Lena to hold. Both deliverables are in place; the memo is drafted but not yet signed.

**1. Deliverables**

| Deliverable | Where | Check |
|---|---|---|
| Memo to Lena Kovalchuk, as a Word document | `/filesystem/Corwyn_PTO_Memo.docx` | `-rw-r--r-- 1 gemini gemini 44199 Dec 6 09:08 /filesystem/Corwyn_PTO_Memo.docx`, file type "Microsoft Word 2007+". It holds the 18 normal parts of a Word file (main text in `word/document.xml`), opens in python-docx and converts to a 5-page PDF in LibreOffice. |
| One OpenProject work package for the site | DER Program Backlog Review (project id 3) | Work package **#47**, the only Corwyn item in the project: Task, New, High, assigned to S. Rennick, 07/14/2025 to 08/04/2025. |

**2. Register:** skipped, because the instruction doesn't ask for a list of requirements or sources. The memo still ends with a list of the record it relies on.

**Why it's a hold.** The Company's RTU at the site has only one power source: a circuit fed from Corwyn's PV switchboard, which sits behind the POI recloser (drawing E-101 Rev C). Under ISA §6.1 the recloser must stay open at all times before PTO except for the witness test, and Corwyn's ISA has no pre-PTO backfeed term. So with the recloser open, the RTU is unpowered. The inverters' points to the RTU go dead too, because the inverters draw control power from their own output.

That means telemetry can't be live and valid when PTO issues, as TCS-02 §5 (items b and c), ISA §6.2 and §7.2, and DIS-01 §6 require. ISA §6.3 and DPS-07 §6.3 also require the first parallel operation to be under SCADA supervision.

Lena's own telemetry confirmation on the 07/14 commissioning checklist (CX-CW-01), dated 07/08/2025, was made during the witness test while the recloser was closed. It doesn't carry forward to 08/04/2025.

**What has to be done, and by whom:**
1. **SCADA/EMS Engineering (Marcus Deele):** specify an RTU power supply that stays live with the recloser open, on a UPS of at least 4 hours, and settle how the inverter points will read as valid.
2. **Corwyn Realty Partners, through Brantley Electric:** install it at Corwyn's cost.
3. **City of Wrenford:** permit the added work and give final approval before it is energized.
4. **SCADA/EMS Engineering:** restore the RTU on the new supply and confirm its points are valid.
5. **Commissioning (S. Rennick):** reopen the telemetry items on the checklist, answer Corwyn's request in writing, and tell the SOC when the work is done.
6. **SOC:** confirm live telemetry at the time of issue.

There are 15 business days to 08/04/2025 and none of these steps had started at 07/14/2025. The date can be met only if every step is finished in order before then. The four matters under separate review are listed in the memo but not addressed.

**Before it goes out:**
- **Signature block is blank.** The reviewing P.E.'s name and licence number aren't anywhere in the record, so those lines need filling in.
- **The RTU being unpowered is inferred, not confirmed.** It comes from the record: the 5.5-hour UPS would have run down about 21:05 on 07/08/2025. The memo asks the SOC to check this at the SCADA display.