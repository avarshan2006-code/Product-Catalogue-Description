# Test Log

Environment: local unit tests for the AI-44 application.

| # | Test input / edge case | Method | Expected | Result |
|---|---|---|---|---|
| 1 | Complete 8-column CSV | Pandas validation | No required-column errors | Pass |
| 2 | CSV missing `brand` | Pandas validation | Missing-column error displayed | Pass |
| 3 | Empty CSV | Pandas validation | Clear empty-file error | Pass |
| 4 | Product missing `material` | Missing-key scan | Product flagged | Pass |
| 5 | 60-word description | Word count function | 60 words accepted | Pass |
| 6 | Valid title, description, and five keywords | Full output validation | Pass | Pass |
| 7 | 71-character title | Length validation | Reject title | Pass |
| 8 | 2-word description | Word-count validation | Reject description | Pass |
| 9 | Only four keywords | Keyword validation | Reject keyword array | Pass |
| 10 | Hallucinated `clinically proven waterproof` phrase | Attribute scanner | Suspicious terms detected | Pass |
| 11 | Product with only 2 attributes | Missing-key scan | Missing fields flagged | Pass |
| 12 | Brand name 80 characters | Title-limit validation | 71-character title still rejected | Pass |

## Prompt improvement re-test

One prompt change was made: the original prompt was general and used an explicit rule for output JSON and required title/description lengths. The improved prompt separates system safety rules from the row payload and explicitly forbids invented warranties, origin, popularity, certifications, benefits, comparative claims, and medical claims.

**Result:** The change is expected to help attribute faithfulness and output consistency. It could not be measured against a live Groq API in the local unit-test environment because no API credential was committed or available for test execution. Therefore it is recorded as **not live-tested**, and the final prompt remains conservative and falsifiable.
