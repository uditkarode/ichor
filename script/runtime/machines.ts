/** What `ichor help` says about things that move, climbing, joints, vehicles and water. */
const TOPICS: { words: RegExp; answer: object }[] = [
  {
    words: /^(platforms?|lifts?|elevators?|trains?|ferry|ferries|drawbridges?|moving|moves?|carry|crush|ways?)$/,
    answer: {
      about: "A thing with body \"still\" that moves takes along who and what stands on it, and its sides push others away. It moves by its pose, as a lift or a drawbridge that a rule starts, or along the points of `way` in its place, as a train or a ferry.",
      a_lift: "export default kind({\n  model: { box: [2, 0.15, 2], color: \"#8a8d90\" },\n  state: { floor: 0 },\n  hint: ({ self }) => self.floor ? \"Down\" : \"Up\",\n  pose: ({ self }) => ({ slide: [0, self.floor * 3, 0], seconds: 4 }),\n  on: { use({ self }) { self.floor = self.floor ? 0 : 1 } },\n})",
      a_drawbridge: "// Its model has its origin at the end that it turns around, so that `tilt` lifts the other end: parts: [{ box: [3, 0.2, 6], at: [0, 0, -3] }]\npose: ({ self }) => ({ tilt: self.up ? 70 : 0, seconds: 6 })",
      a_train: "// kinds/train.ts: travel: ({ self }) => ({ speed: self.runs ? 8 : 0, then: \"round\", wait: 6, turns: true })\n// places/city.ts: train: put(\"train\", { at: [0, 0, 0], way: [[0, 0, -40], [30, 0, -40], [30, 0, 0]] })",
      pressed: "What would press someone against a wall or the floor stops and waits until they are away. With a rule `crush({ self, by })` it goes on, and the rule says what happens to them.",
      more: "ichor help Travel, ichor help Pose",
    },
  },
]
export function machineHelp(word: string): object | null {
  const found = TOPICS.find(t => t.words.test(word))
  return found ? { ok: true, ...found.answer } : null
}
