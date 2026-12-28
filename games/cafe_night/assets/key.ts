import { model } from "ichor"
export default model({ size: [0.03, 0.01, 0.07], parts: [{ cylinder: [0.012, 0.004], material: "brass" }, { box: [0.006, 0.004, 0.05], at: [0, 0, 0.03], material: { of: "brass", rough: 0.3 } }] })
