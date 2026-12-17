// Navigation hints only. These patterns cannot determine medical urgency.
const symptoms = /\b(?:symptoms?|fevers?|feverish|headaches?|migraines?|cough(?:ing)?|cold|chills|pain(?:ful)?|aches?|hurts?|stomachache|backache|sore throat|runny nose|vomit(?:ing|ed)?|nausea|nauseous|diarrh[oe]+a|dizz(?:y|iness)|rash(?:es)?|fatigue|tired|weak(?:ness)?|itch(?:y|ing)|swelling|swollen|burning|unwell|sick|dengue|malaria|bukha?r|bukhaar|khansi|khaansi|dard|chakkar|ulti|sardi)\b|बुखार|खाँ?सी|खांसी|दर्द|उल्टी|चक्कर/i;
const requestDoctor = /\b(?:talk to|speak to|contact|consult|see|find|need|book)\s+(?:(?:a|an|my|online|with)\s+)*(?:doctor|physician|consultation|appointment)\b/i;
const urgent = /\b(?:chest (?:pain|pressure|hurts)|can(?:not|'t|’t|t) breathe|difficulty breathing|trouble breathing|struggling to breathe|shortness of breath|unconscious|not breathing|severe bleeding|overdos(?:e|ed)|face drooping|slurred speech|kill myself|suicidal|emergency|heart attack|stroke|saans nahi|seene mein dard)\b|सीने में दर्द|सांस नहीं/i;

export function offerConsultation(messages) {
  const last = messages.at(-1);
  const question = last?.role === "user" ? last : messages.at(-2);
  if (question?.role !== "user") return false;
  const text = question.content.replace(/\s+/g, " ");
  if (urgent.test(text)) return false;
  if (last.role === "bot" && !last.tone &&
      /emergency services|emergency (?:room|care|department)|immediate medical attention|call (?:911|112|999)/i.test(last.content)) return false;
  return symptoms.test(text) || requestDoctor.test(text);
}
