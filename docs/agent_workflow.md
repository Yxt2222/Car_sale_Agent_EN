## Business Logic for Car Sales Phone Calls

```
In reality, during a sales call, the salesperson is doing three things:
1. Judge if the prospect is a potential customer
2. If yes, can we push forward a small step
3. If not, is there value to follow up
4. Real sales call KPI is not end-to-end car sales, but to schedule a visit/test drive
```

## State Design
- OPENING: Opening greeting
- ASK_INTENT: Ask purchase intent
- ASK_BRAND_BUDGET: Ask purchase intent brand and budget
- RECOMMEND: Recommend vehicle models based on budget and brand
- ASK_CONCERNS: If not interested in recommended models, ask purchase concerns
- PROMOTION: Introduce purchase activities
- SCHEDULE_VISIT: Schedule offline test drive or further meeting
- END: End stage

## Workflow Design
```
OPENING
  ↓
ASK_INTENT
  ├── No intent → END (Stop loss)
  └── Has intent
        ↓
ASK_BRAND_BUDGET
        ├── Information unclear / vague
        │        ↺ (Follow up / clarify)
        └── Information clear
              ↓
RECOMMEND
        ├── Interested
        │      ↓
        │   SCHEDULE_VISIT
        │      ↓
        │     END (Successful end)
        │
        └── Not interested
              ↓
          ASK_CONCERNS
              ├── Has realistic obstruction (money / time / family)
              │       ↓
              │   PROMOTION
              │       ├── Still refuse → END
              |       └── Convinced → SCHEDULE_VISIT
              │── User's answer is not very clear, has concerns but unclear
              |         ↓
              |     ASK_CONCERNS (Continue to follow up)
              │
              │
              └── Pure hesitation / delay
                      ↓
                    END (Polite exit)
```
