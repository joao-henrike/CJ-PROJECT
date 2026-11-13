"use strict";
const { Platform } = require("react-native");

// Design tokens compartilhados com a landing CJ Bank (não inclui dados de cliente).
const COLORS = Object.freeze({
  ink: "#061730",
  inkSoft: "#173454",
  lime: "#69D1FF",
  bg: "#F3F7FC",
  white: "#FFFFFF",
  muted: "#60758D",
  line: "#D8E5F3",
  red: "#B83C59",
  green: "#167C99",
  pale: "#E8F6FF",
  paleBlue: "#E9F1FA",
  navyDeep: "#031124",
  navyCard: "#0B2342",
  cyanBright: "#99E4FF",
  gold: "#E9B56B",
  successPale: "#E6F8F2",
  dangerPale: "#FFF0F3",
  surface: "#FFFFFF",
});
const TYPOGRAPHY = Object.freeze({
  // Web usa Manrope, como a landing. Em Android/iOS o sistema serve de
  // fallback até a equipe licenciar/empacotar fontes nativas na build.
  family: Platform.select({ web: "Manrope, system-ui, sans-serif", ios: "Avenir Next", android: "sans-serif" }),
  trackingHeading: -0.65,
});
const SPACE = Object.freeze({xs:4, sm:8, md:12, lg:18, xl:24, xxl:32});
const RADIUS = Object.freeze({control:13, card:20, hero:25});
module.exports = { COLORS, TYPOGRAPHY, SPACE, RADIUS };
