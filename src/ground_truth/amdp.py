"""Mental status findings: AMDP item names (English), with our own one-line definitions.

Only the item *names* follow the AMDP system; the definitions are our own wording (the AMDP manual is
copyrighted, do not copy text from it). This is a subset relevant to the encoded disorders; add items as
needed. A mentor should check names and definitions.
"""

from __future__ import annotations

# item -> (AMDP domain, our definition)
ITEMS: dict[str, tuple[str, str]] = {
    # consciousness (priority 3b, the confused patient). Names from memory of the AMDP list: UNVERIFIED, mentor to check.
    "lowered_vigilance": ("consciousness", "Less awake than normal: drowsy, slow to respond, drifts off."),
    "clouded_consciousness": ("consciousness", "Cannot grasp the situation clearly; perception and thinking are hazy."),
    # orientation (priority 3b). Names from memory of the AMDP list: UNVERIFIED, mentor to check.
    "disoriented_time": ("orientation", "Does not know the date, month, year or time of day."),
    "disoriented_place": ("orientation", "Does not know where they are."),
    "disoriented_situation": ("orientation", "Does not understand why they are here or what is happening."),
    "disoriented_person": ("orientation", "Does not know who they are, e.g. their own name or age."),
    # attention / memory
    "disturbed_concentration": ("attention_memory", "Has trouble keeping attention on a task or conversation."),
    "disturbed_memory": ("attention_memory", "Has trouble remembering recent events or information."),
    # formal thought disorder
    "inhibited_thinking": ("formal_thought", "Thinking feels blocked or effortful to the patient."),
    "retarded_thinking": ("formal_thought", "Thinking and answers are noticeably slowed."),
    "circumstantial_thinking": ("formal_thought", "Gets to the point only via many unnecessary details."),
    "ruminating": ("formal_thought", "Keeps returning to the same (usually unpleasant) thoughts."),
    "pressured_thinking": ("formal_thought", "Feels driven by a flood of thoughts."),
    "flight_of_ideas": ("formal_thought", "Jumps rapidly between ideas, loosely connected."),
    "incoherence": ("formal_thought", "Speech and thought lose logical connection."),
    "neologisms": ("formal_thought", "Uses invented words or new meanings."),
    # priority 2, its own example. Name from memory of the AMDP list: UNVERIFIED, mentor to check.
    "blocking": ("formal_thought", "The train of thought stops suddenly mid-sentence, without an outside reason."),
    # worries and compulsions
    "distrust": ("worries_compulsions", "Suspects that others mean harm, without delusional certainty."),
    "hypochondriasis": ("worries_compulsions", "Persistent fear of having a serious illness despite reassurance."),
    "phobias": ("worries_compulsions", "Fear of specific objects or situations, with avoidance."),
    "compulsive_thoughts": ("worries_compulsions", "Unwanted thoughts that push in and are recognised as one's own."),
    "compulsive_acts": ("worries_compulsions", "Repeated acts the patient feels driven to perform."),
    # delusions
    "delusional_mood": ("delusions", "Uneasy sense that something strange and meaningful is going on."),
    "delusional_perception": ("delusions", "A real perception is given a delusional meaning."),
    "delusion_of_reference": ("delusions", "Believes neutral events or people refer to them."),
    "delusion_of_persecution": ("delusions", "Firmly believes they are being watched, followed or harmed."),
    "delusion_of_guilt": ("delusions", "Fixed, unfounded conviction of having done serious wrong."),
    "delusion_of_grandeur": ("delusions", "Fixed belief in exceptional importance, powers or identity."),
    # hallucinations
    "auditory_hallucinations_voices": ("hallucinations", "Hears voices when no one is speaking."),
    "other_auditory_hallucinations": ("hallucinations", "Hears noises or sounds without an external source."),
    "visual_hallucinations": ("hallucinations", "Sees things that are not there."),
    # ego disturbances
    "derealisation": ("ego_disturbances", "Surroundings feel unreal, distant or changed."),
    "depersonalisation": ("ego_disturbances", "Feels detached from own body or self."),
    "thought_broadcasting": ("ego_disturbances", "Believes others can hear or know their thoughts."),
    "thought_withdrawal": ("ego_disturbances", "Believes thoughts are taken out of their head."),
    "thought_insertion": ("ego_disturbances", "Believes thoughts are put into their head from outside."),
    "feelings_of_alien_control": ("ego_disturbances", "Feels actions or feelings are controlled from outside."),
    # affect
    "perplexed": ("affect", "Bewildered, cannot make sense of own situation."),
    "feeling_of_loss_of_feeling": ("affect", "Complains of feeling nothing, emotionally empty."),
    "blunted_affect": ("affect", "Shows a narrow range of emotional expression."),
    "depressed": ("affect", "Low, sad mood."),
    "hopeless": ("affect", "Sees no prospect of things getting better."),
    "anxious": ("affect", "Fearful or worried mood."),
    "euphoric": ("affect", "Unusually elevated, cheerful mood out of proportion."),
    "dysphoric": ("affect", "Irritable, sullen, discontented mood."),
    "irritable": ("affect", "Easily annoyed or angered."),
    "inner_restlessness": ("affect", "Feels inwardly tense and unable to settle."),
    "feelings_of_inadequacy": ("affect", "Feels incapable, not good enough."),
    "exaggerated_self_esteem": ("affect", "Overrates own abilities or worth."),
    "feelings_of_guilt": ("affect", "Blames self, feels guilty, out of proportion."),
    "ambivalent": ("affect", "Holds conflicting feelings or intentions at the same time."),
    "labile_affect": ("affect", "Mood shifts quickly and strongly."),
    # drive and psychomotor
    "lack_of_drive": ("drive_psychomotor", "Low initiative and energy to start activities."),
    "inhibited_drive": ("drive_psychomotor", "Wants to act but feels held back from it."),
    "increased_drive": ("drive_psychomotor", "Unusually high energy and activity."),
    "motor_restlessness": ("drive_psychomotor", "Visible fidgeting or inability to sit still."),
    "psychomotor_retardation": ("drive_psychomotor", "Slowed movements and speech."),
    "logorrhoea": ("drive_psychomotor", "Talks excessively, hard to interrupt."),
    "social_withdrawal": ("drive_psychomotor", "Reduces contact with other people."),
    "aggressiveness": ("drive_psychomotor", "Hostile or threatening behaviour."),
    "suicidal_tendencies": ("drive_psychomotor", "Thoughts of death or suicide, up to plans or acts."),
    "self_harm": ("drive_psychomotor", "Deliberately injures self without suicidal intent."),
    # circadian
    "worse_in_the_morning": ("circadian", "Symptoms are worst in the morning."),
    "worse_in_the_evening": ("circadian", "Symptoms are worst in the evening."),
    # sleep and vigilance
    "difficulty_falling_asleep": ("sleep", "Takes long to fall asleep."),
    "interrupted_sleep": ("sleep", "Wakes up repeatedly during the night."),
    "shortened_sleep": ("sleep", "Total sleep time is reduced."),
    "early_awakening": ("sleep", "Wakes much earlier than intended and cannot get back to sleep."),
    "tiredness": ("sleep", "Feels sleepy or tired during the day."),
    # appetite / somatic
    "decreased_appetite": ("appetite", "Eats less, food holds little appeal."),
    "increased_appetite": ("appetite", "Eats more than usual."),
    "palpitations": ("somatic", "Feels heart racing or pounding."),
    "breathing_difficulties": ("somatic", "Feels short of breath or unable to breathe in fully."),
    "dizziness": ("somatic", "Feels light-headed or unsteady."),
    "sweating": ("somatic", "Sweats noticeably without exertion."),
    "tremor": ("somatic", "Trembling of hands or body."),
    "headache": ("somatic", "Head pain, e.g. tension headache."),
    # other features (priority 4, the patient who lacks insight). Names from memory of the AMDP list: UNVERIFIED,
    # mentor to check, including whether they belong to one domain.
    "lack_of_feeling_ill": ("other_features", "Does not feel ill, although others see clear signs of illness."),
    "lack_of_insight": ("other_features", "Does not see their experiences or behaviour as signs of an illness."),
    # observed behaviour (not AMDP; the avatar's first signal)
    "reduced_eye_contact": ("observed_behaviour", "Rarely looks at the interviewer; gaze is mostly averted."),
    # substance-related (not AMDP psychopathology; kept here so facts can refer to them)
    "craving": ("substance", "Strong urge to use the substance."),
    "withdrawal_symptoms": ("substance", "Physical or mental symptoms when not using."),
}

DOMAINS: tuple[str, ...] = tuple(dict.fromkeys(d for d, _ in ITEMS.values()))


def is_item(name: str) -> bool:
    return name in ITEMS
