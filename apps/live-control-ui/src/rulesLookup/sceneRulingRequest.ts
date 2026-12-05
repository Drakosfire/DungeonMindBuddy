export function isSceneRulingSubmit(event?: { nativeEvent?: Event }): boolean {
  return isEvidenceSubmit(event, "scene-ruling");
}

export function isEvidenceSubmit(event: { nativeEvent?: Event } | undefined, value: "scene-ruling" | "source-passage"): boolean {
  return typeof SubmitEvent !== "undefined" && event?.nativeEvent instanceof SubmitEvent
    && event.nativeEvent.submitter?.getAttribute("value") === value;
}

export function sceneRulingRequest(question: string): string {
  return [
    "I need a brief table ruling for this card. If I am looking ahead in Play, use the inspected card.",
    "Check the published adventure for an applicable exception and the rules sources for the general rule. Treat prep notes and played outcomes as context.",
    "When passage tools are available, search for and open the supporting sections before answering.",
    "Give the ruling first and cite the exact passages you verified. If you verified support only at the document level, say so and cite the document. If the evidence is missing or conflicts, identify what the GM has to decide.",
    question.trim(),
  ].join("\n\n");
}

export function sceneSourcePassageRequest(question: string): string {
  return [
    "Find and cite the exact passages in the published adventure saved in this World that answer this question.",
    "Treat Plans, GM adaptations, and played outcomes as context. If the published material does not establish an answer, say what is missing.",
    question.trim(),
  ].join("\n\n");
}
