// Expo Web: a mesma tipografia Manrope da landing CJ Bank.
// Mobile nativo usa fallback de sistema; nenhuma fonte externa é necessária no APK.
import { Platform } from "react-native";

if (Platform.OS === "web" && typeof document !== "undefined") {
  const id = "cj-bank-manrope-stylesheet";
  if (!document.getElementById(id)) {
    const link = document.createElement("link");
    link.id = id;
    link.rel = "stylesheet";
    link.href = "https://fonts.googleapis.com/css2?family=Manrope:wght@400;500;600;700;800&display=swap";
    document.head.appendChild(link);
  }
}
