// Stub Web: impede importar o módulo nativo no bundle do navegador.
const unsupported = async () => {
  throw new Error("NFC só está disponível no development build nativo Android/iOS.");
};

const NfcManager = {
  isSupported: async () => false,
  isEnabled: async () => false,
  start: unsupported,
  requestTechnology: unsupported,
  getTag: unsupported,
  cancelTechnologyRequest: async () => {},
  ndefHandler: { writeNdefMessage: unsupported },
};

const Ndef = {
  text: { decodePayload: unsupported },
  encodeMessage: unsupported,
  textRecord: unsupported,
};

const NfcTech = { Ndef: "Ndef" };

export default NfcManager;
export { Ndef, NfcTech };
