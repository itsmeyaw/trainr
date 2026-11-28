"""Mental status findings: AMDP item names (English), with our own one-line definitions.

Only the item *names* follow the AMDP system; the definitions are our own wording (the AMDP manual is
copyrighted, do not copy text from it). This is a subset relevant to the encoded disorders; add items as
needed. A mentor should check names and definitions.
"""

from __future__ import annotations

from typing import Literal

# item -> (AMDP domain, our definition)
ITEMS: dict[str, tuple[str, str]] = {
    # appearance and contact
    "neglected_appearance": ("appearance_contact", "Clothing or hygiene noticeably neglected."),
    "reduced_contact": ("appearance_contact", "Hard to reach in conversation: little eye contact, few words, distant."),
    # consciousness and orientation
    "reduced_consciousness": ("consciousness_orientation", "Less awake than normal, drowsy, slow to respond."),
    "clouded_consciousness": ("consciousness_orientation", "Thinking and perception muddled, not clear."),
    "disoriented_time": ("consciousness_orientation", "Does not know the date, day or time of year."),
    "disoriented_place": ("consciousness_orientation", "Does not know where they are."),
    "disoriented_situation": ("consciousness_orientation", "Does not grasp the situation they are in."),
    "disoriented_person": ("consciousness_orientation", "Does not know who they are (name, age)."),
    # attention and memory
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
    "aggressiveness": ("danger", "Hostile or threatening behaviour."),
    "suicidal_tendencies": ("danger", "Thoughts of death or suicide, up to plans or acts."),
    "self_harm": ("danger", "Deliberately injures self without suicidal intent."),
    # circadian
    "worse_in_the_morning": ("vegetative", "Symptoms are worst in the morning."),
    "worse_in_the_evening": ("vegetative", "Symptoms are worst in the evening."),
    # sleep and vigilance
    "difficulty_falling_asleep": ("vegetative", "Takes long to fall asleep."),
    "interrupted_sleep": ("vegetative", "Wakes up repeatedly during the night."),
    "shortened_sleep": ("vegetative", "Total sleep time is reduced."),
    "early_awakening": ("vegetative", "Wakes much earlier than intended and cannot get back to sleep."),
    "tiredness": ("vegetative", "Feels sleepy or tired during the day."),
    # appetite / somatic
    "decreased_appetite": ("vegetative", "Eats less, food holds little appeal."),
    "increased_appetite": ("vegetative", "Eats more than usual."),
    "palpitations": ("vegetative", "Feels heart racing or pounding."),
    "breathing_difficulties": ("vegetative", "Feels short of breath or unable to breathe in fully."),
    "dizziness": ("vegetative", "Feels light-headed or unsteady."),
    "sweating": ("vegetative", "Sweats noticeably without exertion."),
    "tremor": ("vegetative", "Trembling of hands or body."),
    "headache": ("vegetative", "Head pain, e.g. tension headache."),
    # insight
    "lack_of_feeling_ill": ("insight", "Does not feel ill despite clear symptoms."),
    "lack_of_insight": ("insight", "Does not see the symptoms as an illness."),
    "refusal_of_treatment": ("insight", "Declines help or treatment."),
    # substance-related (not AMDP psychopathology; kept here so facts can refer to them)
    "craving": ("substance", "Strong urge to use the substance."),
    "withdrawal_symptoms": ("substance", "Physical or mental symptoms when not using."),
}

# Sections of a written psychopathological findings report, in the order clinicians use: consciousness,
# orientation, contact and appearance first; danger to self/others and insight last, where they are not overlooked.
SECTIONS: dict[str, tuple[str, str]] = {  # key -> (English, German)
    "appearance_contact": ("Appearance and contact", "Äußeres Erscheinungsbild, Kontaktverhalten"),
    "consciousness_orientation": ("Consciousness and orientation", "Bewusstsein, Orientierung"),
    "attention_memory": ("Attention, concentration, memory", "Aufmerksamkeit, Konzentration, Gedächtnis"),
    "formal_thought": ("Formal thought", "Formales Denken"),
    "worries_compulsions": ("Worries, phobias, compulsions", "Befürchtungen, Zwänge, Phobien"),
    "delusions": ("Delusions", "Wahn"),
    "hallucinations": ("Perceptual disturbances", "Sinnestäuschungen"),
    "ego_disturbances": ("Ego disturbances", "Ich-Störungen"),
    "affect": ("Mood and affect", "Stimmung und Affekt"),
    "drive_psychomotor": ("Drive and psychomotor activity", "Antrieb und Psychomotorik"),
    "vegetative": ("Sleep, appetite, vegetative", "Schlaf, Appetit, vegetative Symptome"),
    "danger": ("Danger to self and others", "Selbst- und Fremdgefährdung"),
    "insight": ("Insight and willingness for treatment", "Krankheitseinsicht, Behandlungsbereitschaft"),
    "substance": ("Substance-related", "Suchtbezogen"),
}
DOMAINS: tuple[str, ...] = tuple(SECTIONS)
assert all(d in SECTIONS for d, _ in ITEMS.values()), "every item needs a known section"

# Leading syndromes (Leitsyndrom) a findings report names before the diagnosis.
Syndrome = Literal[
    "depressive", "manic", "anxious", "obsessive_compulsive", "paranoid_hallucinatory", "catatonic", "suicidal",
    "thought_disordered", "addictive_behaviour", "delirious", "somatic_complaints", "dementia_like",
]
SYNDROME_BY_RULE: dict[str, str] = {
    "depressive_episode": "depressive", "alcohol_use": "addictive_behaviour", "panic_disorder": "anxious",
    "generalized_anxiety": "anxious", "ptsd": "anxious", "adjustment": "depressive",
    "schizophrenia": "paranoid_hallucinatory",
}


def section_of(item: str) -> str:
    return ITEMS[item][0]


def is_item(name: str) -> bool:
    return name in ITEMS
