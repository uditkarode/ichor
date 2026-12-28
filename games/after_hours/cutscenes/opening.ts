import { cutscene } from "ichor"

/** Who is who, before anyone is called by a name. */
export default cutscene({
  place: "museum",
  shots: [
    {
      camera: { look: [0, 1.6, -3.8], from: "main.south", up: 2.2, fov: 50 }, to: { look: [0, 1.5, -3.8], from: "main.south", up: 1.9, fov: 38 }, seconds: 5,
      says: [null, "The Halden Museum is closed for the night."],
      do: ({ world }) => { world.camera.fade("#000000", { seconds: 0 }); world.camera.fade(null, { seconds: 1.5 }) },
    },
    { camera: { look: "diamond", from: "vault.south", up: 1.7, fov: 22 }, to: { look: "diamond", from: "vault.middle", up: 1.5, fov: 17 }, seconds: 5, says: [null, "There is a blue diamond in the vault. You are here to steal it."] },
    { camera: { look: "bruno", size: "chest", from: 25, follow: true }, says: [null, "This is Bruno. He guards the west wing."] },
    { camera: { look: "hana", size: "chest", from: 25, follow: true }, says: [null, "This is Hana. She guards the east wing."] },
    {
      camera: { look: "ines", over: "player" }, do: ({ world, player }) => { player.lookAt("ines"); world.thing("ines").lookAt(player) },
      says: [[null, "This is Ines. She is your partner."], ["ines", "I'll wait for you here in the lobby. The guards don't come in here."]],
    },
  ],
  end: ({ world }) => { world.talk("plan") },
})
