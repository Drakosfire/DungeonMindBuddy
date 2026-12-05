export function isSceneRulingSubmit(event?: { nativeEvent?: Event }): boolean {
  return typeof SubmitEvent !== "undefined" && event?.nativeEvent instanceof SubmitEvent
    && event.nativeEvent.submitter?.getAttribute("value") === "scene-ruling";
}

export function sceneRulingRequest(question: string): string {
  return [
    "I need a brief table ruling for this card. If I am looking ahead in Play, use the inspected card.",
    "Check the published adventure for an applicable exception and the rules sources for the general rule. Treat prep notes and played outcomes as context.",
    "Give the ruling first and cite the exact passages that support it. If the evidence is missing or conflicts, identify what the GM has to decide.",
    question.trim(),
  ].join("\n\n");
}
