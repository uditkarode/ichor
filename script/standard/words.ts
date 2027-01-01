/** The words of the pause screen in the languages that it has. A game in another language gets the English ones. */
const en = {
  paused: "Paused", resume: "Resume", save: "Save", load: "Load", settings: "Settings", restart: "Restart", quit: "Quit", back: "Back", new_save: "New save", no_saves: "There are no saved games yet.",
  auto: "Automatic", sound: "Sound", controls: "Controls", picture: "Graphics", game: "Game", volume: "Master volume", music: "Music", speech: "Speech", effects: "Effects", mouse_speed: "Mouse speed",
  invert_look: "Invert up and down", upscaling: "Upscaling", full_screen: "Full screen", interface_size: "Menu size", subtitles: "Subtitle size", camera_shake: "Camera shake", language: "Language",
  resolution: "Resolution", detail: "Detail", high: "High", low: "Low", next_start: "This will change the next time you start the game.",
  frame_generation: "Frame generation", on: "On", off: "Off", photo_look: "DLSS 5 photo look",
  native: "Native", quality: "Quality", balanced: "Balanced", performance: "Performance", ultra_performance: "Ultra performance", on_its_own: "Automatic", press_key: "Press a key", stick_speed: "Look speed", rumble: "Controller vibration", press_button: "Press a button", reset: "Reset everything",
  forward: "Forward", backward: "Back", left: "Left", right: "Right", run: "Run", sneak: "Sneak", jump: "Jump", use: "Use", throw: "Throw", saved: "Saved",
  keep: "Save", save_changes: "Save changes?", dont_save: "Don’t save", no_room: "Your graphics card can’t run this game with {}.",
}
export type Words = Readonly<Record<keyof typeof en, string>>
const de: Words = {
  paused: "Pause", resume: "Weiter", save: "Speichern", load: "Laden", settings: "Einstellungen", restart: "Neu beginnen", quit: "Beenden", back: "Zurück", new_save: "Neuer Spielstand", no_saves: "Es gibt noch keine Spielstände.",
  auto: "Automatisch", sound: "Ton", controls: "Steuerung", picture: "Bild", game: "Spiel", volume: "Gesamt", music: "Musik", speech: "Sprache", effects: "Geräusche", mouse_speed: "Mausgeschwindigkeit",
  invert_look: "Oben und unten tauschen", upscaling: "Hochskalierung", full_screen: "Vollbild", interface_size: "Größe der Anzeigen", subtitles: "Größe der Untertitel", camera_shake: "Kamerawackeln", language: "Sprache",
  resolution: "Auflösung", detail: "Details", high: "Hoch", low: "Niedrig", next_start: "Das ändert sich beim nächsten Start des Spiels.",
  frame_generation: "Frame Generation", on: "An", off: "Aus", photo_look: "DLSS 5 Foto-Look",
  native: "Nativ", quality: "Qualität", balanced: "Ausgewogen", performance: "Leistung", ultra_performance: "Ultra-Leistung", on_its_own: "Automatisch", press_key: "Taste drücken", stick_speed: "Geschwindigkeit der Kamera", rumble: "Vibration", press_button: "Knopf drücken", reset: "Alles zurücksetzen",
  forward: "Vorwärts", backward: "Rückwärts", left: "Links", right: "Rechts", run: "Rennen", sneak: "Schleichen", jump: "Springen", use: "Benutzen", throw: "Werfen", saved: "Gespeichert",
  keep: "Speichern", save_changes: "Änderungen speichern?", dont_save: "Nicht speichern", no_room: "Deine Grafikkarte schafft dieses Spiel nicht mit {}.",
}
const fr: Words = {
  paused: "Pause", resume: "Reprendre", save: "Sauvegarder", load: "Charger", settings: "Options", restart: "Recommencer", quit: "Quitter", back: "Retour", new_save: "Nouvelle sauvegarde", no_saves: "Il n’y a pas encore de sauvegarde.",
  auto: "Automatique", sound: "Son", controls: "Commandes", picture: "Image", game: "Jeu", volume: "Volume général", music: "Musique", speech: "Voix", effects: "Effets", mouse_speed: "Vitesse de la souris",
  invert_look: "Inverser haut et bas", upscaling: "Mise à l’échelle", full_screen: "Plein écran", interface_size: "Taille de l’interface", subtitles: "Taille des sous-titres", camera_shake: "Tremblements de caméra", language: "Langue",
  resolution: "Résolution", detail: "Détails", high: "Élevés", low: "Faibles", next_start: "Ce réglage changera au prochain démarrage du jeu.",
  frame_generation: "Génération d’images", on: "Activée", off: "Désactivée", photo_look: "Rendu photo DLSS 5",
  native: "Natif", quality: "Qualité", balanced: "Équilibré", performance: "Performances", ultra_performance: "Ultra performances", on_its_own: "Automatique", press_key: "Appuyez sur une touche", stick_speed: "Vitesse de la caméra", rumble: "Vibrations", press_button: "Appuyez sur un bouton", reset: "Tout réinitialiser",
  forward: "Avancer", backward: "Reculer", left: "Gauche", right: "Droite", run: "Courir", sneak: "Se faufiler", jump: "Sauter", use: "Utiliser", throw: "Lancer", saved: "Sauvegardé",
  keep: "Enregistrer", save_changes: "Enregistrer les changements ?", dont_save: "Ne pas enregistrer", no_room: "Votre carte graphique ne peut pas lancer ce jeu en {}.",
}
const es: Words = {
  paused: "Pausa", resume: "Continuar", save: "Guardar", load: "Cargar", settings: "Ajustes", restart: "Reiniciar", quit: "Salir", back: "Atrás", new_save: "Nueva partida guardada", no_saves: "Aún no hay partidas guardadas.",
  auto: "Automático", sound: "Sonido", controls: "Controles", picture: "Imagen", game: "Juego", volume: "Volumen general", music: "Música", speech: "Voces", effects: "Efectos", mouse_speed: "Velocidad del ratón",
  invert_look: "Invertir arriba y abajo", upscaling: "Escalado", full_screen: "Pantalla completa", interface_size: "Tamaño de la interfaz", subtitles: "Tamaño de los subtítulos", camera_shake: "Vibración de la cámara", language: "Idioma",
  resolution: "Resolución", detail: "Detalle", high: "Alto", low: "Bajo", next_start: "Esto cambiará la próxima vez que inicies el juego.",
  frame_generation: "Generación de fotogramas", on: "Activada", off: "Desactivada", photo_look: "Aspecto de foto DLSS 5",
  native: "Nativo", quality: "Calidad", balanced: "Equilibrado", performance: "Rendimiento", ultra_performance: "Ultrarrendimiento", on_its_own: "Automática", press_key: "Pulsa una tecla", stick_speed: "Velocidad de la cámara", rumble: "Vibración", press_button: "Pulsa un botón", reset: "Restablecer todo",
  forward: "Adelante", backward: "Atrás", left: "Izquierda", right: "Derecha", run: "Correr", sneak: "Agacharse", jump: "Saltar", use: "Usar", throw: "Lanzar", saved: "Guardado",
  keep: "Guardar", save_changes: "¿Guardar los cambios?", dont_save: "No guardar", no_room: "Tu tarjeta gráfica no puede con este juego en {}.",
}
const ja: Words = {
  paused: "一時停止", resume: "再開", save: "セーブ", load: "ロード", settings: "設定", restart: "最初から", quit: "終了", back: "戻る", new_save: "新しいセーブ", no_saves: "セーブデータはまだありません。",
  auto: "オートセーブ", sound: "サウンド", controls: "操作", picture: "画面", game: "ゲーム", volume: "全体の音量", music: "音楽", speech: "音声", effects: "効果音", mouse_speed: "マウスの速さ",
  invert_look: "上下の視点を反転", upscaling: "アップスケーリング", full_screen: "フルスクリーン", interface_size: "表示の大きさ", subtitles: "字幕の大きさ", camera_shake: "カメラの揺れ", language: "言語",
  resolution: "解像度", detail: "画質", high: "高", low: "低", next_start: "次にゲームを起動したときに変わります。",
  frame_generation: "フレーム生成", on: "オン", off: "オフ", photo_look: "DLSS 5 写真のような画質",
  native: "ネイティブ", quality: "クオリティ", balanced: "バランス", performance: "パフォーマンス", ultra_performance: "ウルトラパフォーマンス", on_its_own: "自動", press_key: "キーを押す", stick_speed: "視点の速さ", rumble: "振動", press_button: "ボタンを押す", reset: "すべて元に戻す",
  forward: "前へ", backward: "後ろへ", left: "左へ", right: "右へ", run: "走る", sneak: "しゃがむ", jump: "ジャンプ", use: "使う", throw: "投げる", saved: "セーブしました",
  keep: "保存", save_changes: "変更を保存しますか？", dont_save: "保存しない", no_room: "このグラフィックカードでは{}は使えません。",
}
const ALL: Readonly<Record<string, Words>> = { en, de, fr, es, ja }
export const wordsIn = (language: string): Words => ALL[language] ?? en
/** Languages in their own words, for the choice between them. */
const NAMES: Readonly<Record<string, string>> = {
  en: "English", de: "Deutsch", fr: "Français", es: "Español", it: "Italiano", pt: "Português", nl: "Nederlands", pl: "Polski", cs: "Čeština", sv: "Svenska", da: "Dansk", nb: "Norsk", fi: "Suomi", hu: "Magyar", ro: "Română", tr: "Türkçe",
  el: "Ελληνικά", ru: "Русский", uk: "Українська", bg: "Български", ja: "日本語", zh: "简体中文", zh_tw: "繁體中文", ko: "한국어",
}
export const nameOf = (language: string): string => NAMES[language] ?? language
