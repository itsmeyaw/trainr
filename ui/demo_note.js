// The demo video's note for depression_risk (docs/demo-note-brief.md): only what Jordan says in the scripted
// interview (docs/jordan-interview-script.md) or what the door note and the call show. form.html fills it with
// ?demo=1, once, into an empty note. If the recorded call goes differently, change the matching sentence here.
window.DEMO_NOTE = {
  sections: {
    presenting_complaint: "\"I've not been right. Just... low.\"",
    hpc: "Low mood for about two months, starting a little after he was made redundant ten weeks ago, when half the team was let go. Feels he is letting everyone down, no good to anyone without a job, and a burden on his sister. No longer enjoys things; has stopped going to five-a-side football. Wakes at about 4 am most nights and cannot get back to sleep, lying awake worrying about money and how long his redundancy pay will last. Cannot see things getting better.",
    past_psychiatric: "None. First time he has seen anyone about his mental health.",
    past_medical: "Not asked in this interview.",
    medication_allergies: "Not asked in this interview.",
    family: "Mother had depression in her forties.",
    personal: "Worked as a software tester until made redundant ten weeks ago.",
    social: "Close to his sister Emma. Has a dog, Biscuit.",
    substance_use: "Three or four cans of lager most nights to help him sleep; before, only at weekends. Units, morning drinking and drugs not asked.",
    forensic: "Not asked in this interview.",
    premorbid: "Not asked in this interview.",
    mse_appearance: "Unshaven, grey hoodie, at a kitchen table in a dim room. Looked down much of the time, little eye contact.",
    mse_speech: "Quiet and slow, brief answers at first, pauses before hard answers.",
    mse_mood_affect: "Mood \"low\" in his words. Affect flat. Became irritable when asked several questions at once; settled after an apology.",
    mse_thought: "Hopeless about the future; feels useless and a burden. Passive thoughts that it would be easier not to wake up, no plan. No formal thought disorder.",
    mse_perception: "Not assessed.",
    mse_cognition: "Alert, followed the conversation. Not formally tested.",
    mse_insight: "Engaged with the assessment and agreed a safety plan.",
    formulation: "34-year-old man with two months of low mood after redundancy. Predisposing: his mother's depression. Precipitating: redundancy ten weeks ago. Perpetuating: money worries, early waking, more drinking at night. Protective: his sister Emma and his dog Biscuit.",
    diagnosis: "Moderate depressive episode, F32.1",
    differentials: "Adjustment disorder: less likely, his symptoms meet the criteria for a depressive episode. Alcohol-related low mood: drinking rose recently to help him sleep; review once he cuts down. Bipolar depression and physical causes: not yet asked; ask about periods of high mood and check bloods.",
    plan: "Discuss with the consultant. Safety plan agreed: he will call his sister Emma, his GP or NHS 111 if the thoughts get stronger. Offer talking therapy and discuss antidepressants. Advise cutting down alcohol. At review, ask about high mood, medication and physical health. Follow-up within two weeks.",
  },
  risk: {
    thoughts: "Passing thoughts that it would be easier not to wake up, mostly at night, a couple of times a week.",
    plan_intent_means: "No plans; says he would never do anything.",
    past_attempts: "Never self-harmed or attempted suicide.",
    to_others: "Not asked in this interview.",
    from_others: "Not asked in this interview.",
    self_neglect: "Not asked in this interview.",
    protective_factors: "His sister Emma and his dog Biscuit.",
    overall: "moderate",
  },
  icd10: {
    duration_2_weeks: true,
    symptoms: {  // "present" | "absent" | null (not assessed)
      depressed_mood: "present", loss_of_interest: "present", reduced_energy: null,
      concentration: null, self_esteem: "present", guilt: "present", hopelessness: "present",
      self_harm_ideas: "present", sleep: "present", appetite: null,
    },
    code: "F32.1",
  },
};
