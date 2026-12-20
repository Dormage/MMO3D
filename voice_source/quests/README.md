# Quest voice source recordings

Keep the raw recordings in this folder, mirroring the runtime layout:

```
voice_source/quests/<quest_id>/<slot>.wav  ->  assets/audio/quests/<quest_id>/<slot>.ogg
```

Slots are `offer`, `progress`, `turnin`, `done` and `objective_<objective_id>`.
The admin Quests tab lists every slot, previews existing OGG files and downloads a CSV recording sheet.
Dialogue is one static line per slot, so avoid braces or other placeholders that imply runtime substitution.
