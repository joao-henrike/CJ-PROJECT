import React, { useEffect, useRef, useState } from "react";
import {
  ActivityIndicator, Alert, Image, KeyboardAvoidingView, Platform, Pressable,
  ScrollView, StatusBar, StyleSheet, Text, TextInput, View
} from "react-native";
import { SafeAreaProvider, SafeAreaView } from "react-native-safe-area-context";
import { StatusBar as ExpoStatusBar } from "expo-status-bar";
import * as SecureStore from "./session-store";
import NfcManager, { Ndef, NfcTech } from "./nfc-api";
import CJ_BANK_LOGO from "./assets/cj-bank-banner.base64.json";
const { centsOf, keyForRequest, parsePaymentTag, nfcPaymentFingerprint, buildPaymentTag, createIdempotencyKeyStore, shouldKeepIdempotencyKey } = require("./banking-logic");

const API_BASE = String(process.env.EXPO_PUBLIC_API_URL || "http://127.0.0.1:8080").replace(/\/+$/, "");

const TOKEN_KEY = "cjbank.mobile.jwt";
const COLORS = {
  ink: "#071A32", inkSoft: "#183A5A", lime: "#43C9F5", bg: "#F3F7FC",
  white: "#FFFFFF", muted: "#71839A", line: "#DCE7F2", red: "#D94D61",
  green: "#087FB8", pale: "#E2F5FD", paleBlue: "#EAF1F8"
};

function money(cents) {
  return (Number(cents || 0) / 100).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
}
function errorMessage(data, fallback) {
  return (data && (data.error || data.detail || data.message)) || fallback || "Não foi possível concluir a operação.";
}

function Button({ title, onPress, disabled, secondary, danger, compact }) {
  return (
    <Pressable accessibilityRole="button" onPress={onPress} disabled={disabled}
      style={[styles.button, secondary && styles.buttonSecondary, danger && styles.buttonDanger, compact && styles.buttonCompact, disabled && styles.disabled]}>
      <Text style={[styles.buttonText, secondary && styles.buttonTextSecondary, danger && styles.buttonTextDanger]}>{title}</Text>
    </Pressable>
  );
}
function Field({ label, value, onChangeText, placeholder, secureTextEntry, keyboardType, autoCapitalize, editable, helper }) {
  return (
    <View style={styles.field}>
      <Text style={styles.fieldLabel}>{label}</Text>
      <TextInput style={styles.input} value={value} onChangeText={onChangeText} placeholder={placeholder || ""}
        placeholderTextColor="#9AA8A8" secureTextEntry={!!secureTextEntry} keyboardType={keyboardType || "default"}
        autoCapitalize={autoCapitalize || "none"} autoCorrect={false} editable={editable !== false} />
      {helper ? <Text style={styles.helper}>{helper}</Text> : null}
    </View>
  );
}
function SectionTitle({ title, action, onAction }) {
  return (
    <View style={styles.sectionTitleRow}>
      <Text style={styles.sectionTitle}>{title}</Text>
      {action ? <Pressable onPress={onAction}><Text style={styles.actionText}>{action}</Text></Pressable> : null}
    </View>
  );
}
function CardFace({ card, holder }) {
  const frozen = card.status === "frozen";
  return (
    <View style={[styles.cardFace, frozen && styles.cardFrozen]}>
      <View style={styles.cardTop}>
        <View><Text style={styles.cardBrand}>CJ BANK</Text><Text style={styles.cardKind}>CARTÃO VIRTUAL</Text></View>
        <Text style={styles.contactless}>)))</Text>
      </View>
      <View style={styles.cardChip}><View style={styles.chipLine} /></View>
      <Text style={styles.cardNumber}>••••  ••••  ••••  {card.last4}</Text>
      <View style={styles.cardBottom}>
        <View style={{ flex: 1 }}><Text style={styles.cardCaption}>TITULAR</Text><Text style={styles.cardHolder}>{holder || "CLIENTE CJ BANK"}</Text></View>
        <View><Text style={styles.cardCaption}>STATUS</Text><Text style={styles.cardHolder}>{frozen ? "BLOQUEADO" : "ATIVO"}</Text></View>
        <View style={styles.cardCircleA} /><View style={styles.cardCircleB} />
      </View>
    </View>
  );
}
function TransactionRow({ item, onPress }) {
  const outgoing = item.direction === "out";
  const bad = item.status === "failed";
  const label = item.kind === "payment" ? (item.billerName || "Pagamento") : (item.kind === "pix" ? "Pix" : "Transferência");
  return (
    <Pressable accessibilityRole="button" onPress={() => onPress && onPress(item)} style={styles.transactionRow}>
      <View style={[styles.transactionIcon, outgoing && styles.transactionOut, bad && styles.transactionBad]}>
        <Text style={styles.transactionIconText}>{bad ? "!" : outgoing ? "↗" : "↙"}</Text>
      </View>
      <View style={styles.transactionInfo}>
        <Text style={styles.transactionName}>{label}</Text>
        <Text style={styles.transactionMeta}>{item.counterparty || "Conta CJ Bank"} · {new Date(item.createdAt).toLocaleDateString("pt-BR")}</Text>
      </View>
      <Text style={[styles.transactionAmount, outgoing && styles.outAmount, bad && styles.badAmount]}>
        {outgoing ? "−" : "+"}{money(item.amountCents)}
      </Text>
    </Pressable>
  );
}

function BankApp() {
  const idempotencyKeysRef = useRef(null);
  if (idempotencyKeysRef.current === null) idempotencyKeysRef.current = createIdempotencyKeyStore();
  const [booting, setBooting] = useState(true);
  const [token, setToken] = useState(null);
  const [profile, setProfile] = useState(null);
  const [transactions, setTransactions] = useState([]);
  const [cards, setCards] = useState([]);
  const [pixKeys, setPixKeys] = useState([]);
  const [pixKeyType, setPixKeyType] = useState("random");
  const [billName, setBillName] = useState("");
  const [billAmount, setBillAmount] = useState("");
  const [showBalance, setShowBalance] = useState(true);
  const [statementFilter, setStatementFilter] = useState("all");
  const [screen, setScreen] = useState("home");
  const [busy, setBusy] = useState(false);
  const [authMode, setAuthMode] = useState("login");
  const [username, setUsername] = useState("cliente1");
  const [password, setPassword] = useState("teste123");
  const [fullName, setFullName] = useState("");
  const [cpf, setCpf] = useState("");
  const [transferMode, setTransferMode] = useState("transfer");
  const [destination, setDestination] = useState("");
  const [amount, setAmount] = useState("");
  const [merchant, setMerchant] = useState("Loja demonstrativa");
  const [nfcAmount, setNfcAmount] = useState("12,50");
  const [nfcBusy, setNfcBusy] = useState(false);
  const [nfcTag, setNfcTag] = useState(null);
  const [mfaRequired, setMfaRequired] = useState(false);
  const [mfaCode, setMfaCode] = useState("");
  const [pendingMfaAction, setPendingMfaAction] = useState(null);

  async function request(path, options, authToken) {
    const opts = options || {};
    const headers = Object.assign({ Accept: "application/json" }, opts.headers || {});
    const activeToken = typeof authToken === "string" ? authToken : token;
    if (activeToken) headers.Authorization = "Bearer " + activeToken;
    if (opts.body && !headers["Content-Type"]) headers["Content-Type"] = "application/json";
    let response;
    try {
      response = await fetch(API_BASE + path, Object.assign({}, opts, { headers: headers }));
    } catch (_) {
      throw new Error("Não foi possível conectar à API em " + API_BASE + ". Confira o IP e a rede.");
    }
    const data = response.status === 204 ? null : await response.json().catch(() => ({}));
    if (!response.ok) {
      const error = new Error(errorMessage(data, "Erro HTTP " + response.status));
      error.status = response.status;
      error.code = data && typeof data.error === "string" ? data.error : null;
      throw error;
    }
    return data;
  }

  async function loadData(activeToken) {
    const t = activeToken || token;
    const results = await Promise.all([
      request("/api/accounts/me", {}, t),
      request("/api/accounts/transactions?limit=50", {}, t),
      request("/api/accounts/cards", {}, t),
      request("/api/pix/keys", {}, t)
    ]);
    setProfile(results[0]);
    setTransactions(Array.isArray(results[1].items) ? results[1].items : []);
    setCards(Array.isArray(results[2].items) ? results[2].items : []);
    setPixKeys(Array.isArray(results[3].items) ? results[3].items : []);
  }

  useEffect(() => {
    let mounted = true;
    (async () => {
      try {
        const saved = await SecureStore.getItemAsync(TOKEN_KEY);
        if (saved) {
          if (mounted) setToken(saved);
          await loadData(saved);
        }
      } catch (error) {
        Alert.alert("Sessão", error.message || "Não foi possível restaurar a sessão.");
      } finally {
        if (mounted) setBooting(false);
      }
    })();
    return () => { mounted = false; };
  }, []);

  async function finishLogin(newToken) {
    await SecureStore.setItemAsync(TOKEN_KEY, newToken);
    setToken(newToken);
    await loadData(newToken);
    setScreen("home");
  }

  async function authenticate() {
    if (busy) return;
    setBusy(true);
    try {
      if (authMode === "login") {
        const result = await request("/api/auth/login", {
          method: "POST",
          body: JSON.stringify({ username: username.trim(), password: password })
        }, null);
        if (!result.token) throw new Error("O backend não retornou um token de sessão.");
        await finishLogin(result.token);
      } else {
        const digits = cpf.replace(/\D/g, "");
        if (!fullName.trim() || digits.length !== 11 || password.length < 8) {
          throw new Error("Informe nome, CPF fictício com 11 dígitos e senha com pelo menos 8 caracteres.");
        }
        const result = await request("/api/auth/signup", {
          method: "POST",
          body: JSON.stringify({ fullName: fullName.trim(), username: digits, documentId: digits, password: password })
        }, null);
        if (!result.token) throw new Error("O backend não retornou um token de sessão.");
        await finishLogin(result.token);
      }
    } catch (error) {
      Alert.alert("Não foi possível entrar", error.message || "Tente novamente.");
    } finally {
      setBusy(false);
    }
  }

  async function logout() {
    await SecureStore.deleteItemAsync(TOKEN_KEY).catch(() => {});
    setToken(null);
    setProfile(null);
    setCards([]);
    setTransactions([]);
    setPassword("");
    setScreen("home");
  }

  async function refresh() {
    if (busy) return;
    setBusy(true);
    try { await loadData(); }
    catch (error) { Alert.alert("Atualização", error.message); }
    finally { setBusy(false); }
  }

  async function createCard() {
    if (busy) return;
    setBusy(true);
    try {
      await request("/api/accounts/cards", { method: "POST", body: JSON.stringify({ type: "virtual" }) });
      await loadData();
      Alert.alert("Cartão criado", "Seu cartão virtual demonstrativo está pronto.");
    } catch (error) { Alert.alert("Cartões", error.message); }
    finally { setBusy(false); }
  }

  async function toggleCard(card) {
    const nextStatus = card.status === "frozen" ? "active" : "frozen";
    setBusy(true);
    try {
      await request("/api/accounts/cards/" + card.id + "/status", {
        method: "POST", body: JSON.stringify({ status: nextStatus })
      });
      await loadData();
    } catch (error) { Alert.alert("Cartões", error.message); }
    finally { setBusy(false); }
  }

  async function submitTransfer() {
    const cents = centsOf(amount);
    const dest = destination.trim();
    if (!dest || !cents) {
      Alert.alert("Dados incompletos", "Informe um destinatário e um valor válido maior que R$ 0,00.");
      return;
    }
    if (busy) return;
    const requestFingerprint = JSON.stringify(["transfer", transferMode, dest, cents]);
    setBusy(true);
    try {
      const recipient = await request("/api/accounts/lookup/" + encodeURIComponent(dest));
      const title = transferMode === "pix" ? "Confirmar Pix" : "Confirmar transferência";
      Alert.alert(title, "Destinatário: " + (recipient.holderName || "Conta") + "\nConta: " + recipient.accountNumber + "\nValor: " + money(cents), [
        { text: "Cancelar", style: "cancel", onPress: () => setBusy(false) },
        { text: "Confirmar", onPress: async () => {
          try {
            const path = transferMode === "pix" ? "/api/pix/transfers" : "/api/accounts/transfers";
            const payload = transferMode === "pix"
              ? { pixKey: dest, amountCents: cents }
              : { destIdentifier: dest, amountCents: cents };
            const result = await request(path, {
              method: "POST",
              headers: { "Idempotency-Key": idempotencyKeysRef.current.get(requestFingerprint) },
              body: JSON.stringify(payload)
            });
            idempotencyKeysRef.current.clear(requestFingerprint);
            setAmount("");
            setDestination("");
            setScreen("history");
            try {
              await loadData();
              Alert.alert("Operação concluída", "Transação nº " + result.transactionId + "\nValor: " + money(result.amountCents));
            } catch (_) {
              Alert.alert("Operação concluída", "Transação nº " + result.transactionId + " foi registrada. Não consegui atualizar o saldo/extrato agora; use Atualizar extrato.");
            }
          } catch (error) {
            if (error.code === "MFA_REQUIRED") {
              queueMfaAction({
                kind: "transfer", path, payload, requestFingerprint,
                idempotencyKey: idempotencyKeysRef.current.get(requestFingerprint)
              });
              return;
            }
            if (!shouldKeepIdempotencyKey(error)) idempotencyKeysRef.current.clear(requestFingerprint);
            Alert.alert("Operação não confirmada", (error.message || "Não foi possível confirmar a operação.") + "\nSe a conexão caiu, tente novamente com os mesmos dados; a chave de idempotência será reutilizada.");
          } finally {
            setBusy(false);
          }
        }}
      ]);
    } catch (error) {
      setBusy(false);
      Alert.alert("Destinatário não localizado", error.message);
    }
  }

  async function createPixKey() {
    if (busy) return;
    setBusy(true);
    try {
      const created = await request("/api/pix/keys", {
        method: "POST",
        body: JSON.stringify({ keyType: pixKeyType })
      });
      await loadData();
      Alert.alert("Chave Pix pronta", (created && created.value ? created.value : "Sua chave foi processada.") +
        "\n\nUse-a para receber transferências nesta conta de demonstração.");
    } catch (error) {
      Alert.alert("Não foi possível criar a chave", error.message || "Tente novamente.");
    } finally {
      setBusy(false);
    }
  }

  function confirmDeletePixKey(key) {
    Alert.alert("Excluir chave Pix", "Deseja remover esta chave da sua conta demonstrativa?", [
      { text: "Cancelar", style: "cancel" },
      { text: "Excluir", style: "destructive", onPress: async () => {
        setBusy(true);
        try {
          await request("/api/pix/keys/" + key.id, { method: "DELETE" });
          await loadData();
          Alert.alert("Chave removida", "A chave Pix foi excluída.");
        } catch (error) {
          Alert.alert("Não foi possível excluir", error.message || "Tente novamente.");
        } finally {
          setBusy(false);
        }
      }}
    ]);
  }

  function submitBillPayment() {
    const cents = centsOf(billAmount);
    const bill = billName.trim();
    if (!bill || bill.length > 120 || !cents) {
      Alert.alert("Confira os dados", "Informe o nome da conta/serviço e um valor maior que R$ 0,00.");
      return;
    }
    if (busy) return;
    const requestFingerprint = JSON.stringify(["bill-payment", bill, cents]);
    Alert.alert("Revisar pagamento", "Serviço: " + bill + "\nValor: " + money(cents) +
      "\n\nPagamento de demonstração; o valor será lançado no ledger local.", [
      { text: "Voltar", style: "cancel" },
      { text: "Confirmar pagamento", onPress: async () => {
        setBusy(true);
        try {
          const result = await request("/api/payments/create", {
            method: "POST",
            headers: { "Idempotency-Key": idempotencyKeysRef.current.get(requestFingerprint) },
            body: JSON.stringify({ billerName: bill, amountCents: cents })
          });
          idempotencyKeysRef.current.clear(requestFingerprint);
          setBillAmount("");
          setScreen("history");
          try {
            await loadData();
            Alert.alert("Pagamento registrado", "Comprovante nº " + result.transactionId + "\nValor: " + money(result.amountCents));
          } catch (_) {
            Alert.alert("Pagamento registrado", "Comprovante nº " + result.transactionId + " foi registrado. Não consegui atualizar o saldo/extrato agora; use Atualizar extrato.");
          }
        } catch (error) {
          if (error.code === "MFA_REQUIRED") {
            queueMfaAction({
              kind: "bill", path: "/api/payments/create",
              payload: { billerName: bill, amountCents: cents }, requestFingerprint,
              idempotencyKey: idempotencyKeysRef.current.get(requestFingerprint)
            });
            return;
          }
          if (!shouldKeepIdempotencyKey(error)) idempotencyKeysRef.current.clear(requestFingerprint);
          Alert.alert("Pagamento não confirmado", (error.message || "Não foi possível confirmar o pagamento.") + "\nSe a conexão caiu, tente novamente com os mesmos dados; a chave de idempotência será reutilizada.");
        } finally {
          setBusy(false);
        }
      }}
    ]);
  }

  async function openTransaction(item) {
    if (!item || !item.id) return;
    try {
      const detail = await request("/api/accounts/transactions/" + item.id);
      const lines = [
        "Valor: " + money(detail.amountCents),
        "Status: " + (detail.status || "—"),
        "Origem: " + (detail.from && detail.from.holderName || "—"),
        "Destino: " + (detail.to && detail.to.holderName || "—"),
        "Conta destino: " + (detail.to && detail.to.accountNumber || "—"),
        "Data: " + (detail.createdAt ? new Date(detail.createdAt).toLocaleString("pt-BR") : "—")
      ];
      if (detail.failureReason) lines.push("Motivo: " + detail.failureReason);
      Alert.alert("Detalhes da movimentação", lines.join("\n"));
    } catch (error) {
      Alert.alert("Detalhe indisponível", error.message || "Não foi possível abrir o comprovante.");
    }
  }

  async function scanNfc() {
    if (Platform.OS === "web") {
      Alert.alert("NFC indisponível", "O NFC requer build nativa e um telefone físico compatível.");
      return;
    }
    if (nfcBusy) return;
    setNfcBusy(true);
    let requested = false;
    try {
      await NfcManager.start();
      await NfcManager.requestTechnology(NfcTech.Ndef);
      requested = true;
      const tag = await NfcManager.getTag();
      const records = (tag && tag.ndefMessage) || [];
      let decoded = "";
      for (const record of records) {
        try {
          const value = Ndef.text.decodePayload(record.payload);
          if (value) { decoded = value; break; }
        } catch (_) {}
      }
      if (!decoded) throw new Error("A etiqueta não contém uma mensagem NDEF de texto.");
      const payment = parsePaymentTag(decoded);
      setNfcTag(payment);
      Alert.alert("Confira o pagamento NFC", payment.merchant + "\nValor: " + money(payment.amountCents) + "\n\nNenhum pagamento será feito sem sua confirmação.", [
        { text: "Cancelar", style: "cancel", onPress: () => setNfcTag(null) },
        { text: "Confirmar e pagar", onPress: () => payNfc(payment) }
      ]);
    } catch (error) {
      Alert.alert("Leitura NFC", error.message || "Não foi possível ler a etiqueta.");
    } finally {
      if (requested) await NfcManager.cancelTechnologyRequest().catch(() => {});
      setNfcBusy(false);
    }
  }

  async function writeNfc() {
    if (Platform.OS === "web") {
      Alert.alert("NFC indisponível", "A gravação NDEF requer build nativa e um telefone com NFC.");
      return;
    }
    const cents = centsOf(nfcAmount);
    if (!merchant.trim() || merchant.trim().length > 120 || !cents) {
      Alert.alert("Dados inválidos", "Informe o nome do lojista e um valor válido.");
      return;
    }
    setNfcBusy(true);
    let requested = false;
    try {
      await NfcManager.start();
      await NfcManager.requestTechnology(NfcTech.Ndef);
      requested = true;
      const content = buildPaymentTag({
        amountCents: cents,
        merchant: merchant.trim(),
        requestId: keyForRequest()
      });
      const bytes = Ndef.encodeMessage([Ndef.textRecord(content)]);
      if (!bytes) throw new Error("Não foi possível codificar a mensagem NDEF.");
      await NfcManager.ndefHandler.writeNdefMessage(bytes);
      Alert.alert("Etiqueta gravada", "A etiqueta NFC agora contém uma solicitação de pagamento demonstrativo. Ela não contém dados de cartão.");
    } catch (error) {
      Alert.alert("Gravação NFC", error.message || "Não foi possível gravar. Use uma etiqueta NDEF gravável.");
    } finally {
      if (requested) await NfcManager.cancelTechnologyRequest().catch(() => {});
      setNfcBusy(false);
    }
  }

  async function payNfc(payment) {
    const active = cards.find(card => card.status === "active");
    if (!active) {
      Alert.alert("Cartão ativo necessário", "Crie um cartão virtual ou desbloqueie um existente antes de pagar.");
      setScreen("cards");
      return;
    }

    const retryFingerprint = nfcPaymentFingerprint(payment);
    const idempotencyKey = payment.requestIdFromTag
      ? payment.requestId
      : idempotencyKeysRef.current.get(retryFingerprint);

    setBusy(true);
    try {
      const result = await request("/api/accounts/cards/payments", {
        method: "POST",
        headers: { "Idempotency-Key": idempotencyKey },
        body: JSON.stringify({
          cardId: active.id,
          destIdentifier: payment.destination,
          amountCents: payment.amountCents,
          billerName: payment.merchant
        })
      });

      if (!payment.requestIdFromTag) idempotencyKeysRef.current.clear(retryFingerprint);
      setNfcTag(null);
      setScreen("history");
      const receipt = payment.merchant + "\nValor: " + money(result.amountCents || payment.amountCents) + "\nTransação nº " + result.transactionId;
      try {
        await loadData();
        Alert.alert("Pagamento demonstrativo aprovado", receipt);
      } catch (_) {
        Alert.alert("Pagamento aprovado", receipt + "\nA movimentação foi registrada, mas não consegui atualizar o saldo/extrato. Use Atualizar extrato.");
      }
    } catch (error) {
      if (error.code === "MFA_REQUIRED") {
        queueMfaAction({
          kind: "nfc", path: "/api/accounts/cards/payments", payment, retryFingerprint, idempotencyKey,
          payload: {
            cardId: active.id, destIdentifier: payment.destination,
            amountCents: payment.amountCents, billerName: payment.merchant
          }
        });
        return;
      }
      if (!payment.requestIdFromTag && !shouldKeepIdempotencyKey(error)) {
        idempotencyKeysRef.current.clear(retryFingerprint);
      }
      Alert.alert("Pagamento não concluído", (error.message || "Não foi possível concluir o pagamento.") +
        "\nSe a conexão caiu, tente novamente; a chave de idempotência será reutilizada.");
    } finally { setBusy(false); }
  }

  function queueMfaAction(action) {
    setPendingMfaAction(action);
    setMfaRequired(true);
    setMfaCode("");
    Alert.alert(
      "Confirmação MFA necessária",
      "Esta conta exige um código TOTP de seis dígitos. Informe o código atual no painel da tela para confirmar a operação."
    );
  }

  async function submitPendingMfa() {
    const action = pendingMfaAction;
    const code = String(mfaCode || "").replace(/[^0-9]/g, "");
    if (!action) return;
    if (!/^[0-9]{6}$/.test(code)) {
      Alert.alert("Código incompleto", "Informe o código TOTP atual com seis dígitos.");
      return;
    }
    if (busy) return;
    setBusy(true);
    try {
      const result = await request(action.path, {
        method: "POST",
        headers: {
          "Idempotency-Key": action.idempotencyKey,
          "X-Transaction-TOTP": code
        },
        body: JSON.stringify(action.payload)
      });
      if (action.kind === "transfer") {
        idempotencyKeysRef.current.clear(action.requestFingerprint);
        setAmount("");
        setDestination("");
      } else if (action.kind === "bill") {
        idempotencyKeysRef.current.clear(action.requestFingerprint);
        setBillAmount("");
      } else if (action.kind === "nfc") {
        if (!action.payment.requestIdFromTag) idempotencyKeysRef.current.clear(action.retryFingerprint);
        setNfcTag(null);
      }
      setPendingMfaAction(null);
      setMfaRequired(false);
      setMfaCode("");
      setScreen("history");
      const operationName = action.kind === "nfc" ? action.payment.merchant
        : action.kind === "bill" ? action.payload.billerName : "Transferência";
      const receipt = operationName + "\nValor: " + money(result.amountCents) +
        "\nTransação nº " + result.transactionId;
      try {
        await loadData();
        Alert.alert("Operação aprovada", receipt);
      } catch (_) {
        Alert.alert("Operação aprovada", receipt + "\nA movimentação foi registrada, mas não consegui atualizar o saldo/extrato agora.");
      }
    } catch (error) {
      const invalidTotp = error.code === "MFA_REQUIRED" ||
        (error.status === 403 && /mfa|totp|codigo/i.test(error.message || ""));
      if (invalidTotp) {
        setMfaRequired(true);
        setMfaCode("");
        Alert.alert("Código TOTP inválido ou expirado", "Use o código atual do autenticador e tente novamente. A operação permanece pendente de confirmação.");
      } else if (shouldKeepIdempotencyKey(error)) {
        setMfaRequired(true);
        setMfaCode("");
        Alert.alert("Operação não confirmada", (error.message || "Não foi possível confirmar a operação.") +
          "\nA mesma chave de idempotência será mantida para uma tentativa segura.");
      } else {
        if (action.kind === "transfer" || action.kind === "bill") {
          idempotencyKeysRef.current.clear(action.requestFingerprint);
        } else if (!action.payment.requestIdFromTag) {
          idempotencyKeysRef.current.clear(action.retryFingerprint);
        }
        if (action.kind === "nfc") setNfcTag(null);
        setPendingMfaAction(null);
        setMfaRequired(false);
        setMfaCode("");
        Alert.alert("Operação recusada", error.message || "Não foi possível confirmar a operação.");
      }
    } finally {
      setBusy(false);
    }
  }

  function navigate(next) {
    setScreen(next);
    if (next === "home") refresh();
  }

  const balance = profile && profile.account ? profile.account.balanceCents : 0;
  const name = profile && profile.fullName ? profile.fullName : "Cliente CJ Bank";

  if (booting) {
    return <SafeAreaProvider><SafeAreaView style={styles.centerScreen}><ActivityIndicator size="large" color={COLORS.ink} /><Text style={styles.helper}>Carregando sua sessão…</Text></SafeAreaView></SafeAreaProvider>;
  }

  if (!token) {
    return (
      <SafeAreaProvider>
        <SafeAreaView style={styles.authScreen}>
          <ExpoStatusBar style="light" />
          <View style={styles.authHero}>
            <Image source={{ uri: "data:image/jpeg;base64," + CJ_BANK_LOGO.data }} style={styles.authLogo} resizeMode="contain" accessibilityLabel="CJ Bank" />
            <Text style={styles.brandSub}>SUA VIDA FINANCEIRA, EM UM SÓ LUGAR.</Text>
            <View style={styles.heroOrb} />
            <Text style={styles.heroHeadline}>O seu dinheiro,{ "\n" }em movimento.</Text>
            <Text style={styles.heroCopy}>Um ambiente bancário demonstrativo para testar conta, cartões, transferências e NFC.</Text>
          </View>
          <KeyboardAvoidingView behavior={Platform.OS === "ios" ? "padding" : "height"} style={styles.authPanel} keyboardVerticalOffset={0}>
            <ScrollView contentContainerStyle={styles.authPanelContent} keyboardShouldPersistTaps="handled" showsVerticalScrollIndicator={false}>
            <Text style={styles.screenTitle}>{authMode === "login" ? "Bem-vindo de volta" : "Abra sua conta"}</Text>
            <Text style={styles.bodyMuted}>{authMode === "login" ? "Entre para acessar seu painel." : "Use somente dados fictícios neste laboratório."}</Text>
            {authMode === "signup" ? <Field label="Nome completo" value={fullName} onChangeText={setFullName} placeholder="Nome demonstrativo" autoCapitalize="words" /> : null}
            {authMode === "signup" ? <Field label="CPF fictício" value={cpf} onChangeText={setCpf} placeholder="Somente números" keyboardType="number-pad" /> : null}
            {authMode === "login" ? <Field label="Usuário" value={username} onChangeText={setUsername} placeholder="cliente1" /> : null}
            <Field label="Senha" value={password} onChangeText={setPassword} placeholder="Sua senha" secureTextEntry />
            <Button title={busy ? "Aguarde…" : authMode === "login" ? "Entrar na conta" : "Criar conta"} onPress={authenticate} disabled={busy} />
            <Pressable style={styles.switchAuth} onPress={() => setAuthMode(authMode === "login" ? "signup" : "login")}>
              <Text style={styles.actionText}>{authMode === "login" ? "Ainda não tem conta? Cadastre-se" : "Já tem uma conta? Entrar"}</Text>
            </Pressable>
            {authMode === "login" ? <Text style={styles.demoHint}>Acesso de teste: cliente1 / teste123</Text> : null}
            <Text style={styles.disclaimer}>Demonstração acadêmica. Não use dinheiro, cartões ou credenciais reais.</Text>
            </ScrollView>
          </KeyboardAvoidingView>
        </SafeAreaView>
      </SafeAreaProvider>
    );
  }

  function renderHome() {
    return (
      <>
        <View style={styles.greetingRow}>
          <View><Text style={styles.eyebrow}>CONTA DIGITAL</Text><Text style={styles.screenTitle}>Olá, {name.split(" ")[0]}.</Text></View>
          <Pressable style={styles.avatar} onPress={() => setScreen("profile")}><Text style={styles.avatarText}>{name.split(/\s+/).slice(0,2).map(x=>x[0]).join("").toUpperCase()}</Text></Pressable>
        </View>
        <View style={styles.balanceCard}>
          <View style={styles.balanceTop}><Text style={styles.balanceLabel}>SALDO DISPONÍVEL</Text><View style={styles.liveTag}><View style={styles.liveDot}/><Text style={styles.liveText}>DEMO</Text></View></View>
          <Pressable accessibilityRole="button" accessibilityLabel={showBalance ? "Ocultar saldo" : "Mostrar saldo"} onPress={() => setShowBalance(!showBalance)}><Text style={styles.balanceValue}>{showBalance ? money(balance) : "R$ ••••••"}</Text><Text style={styles.balanceVisibility}>{showBalance ? "Toque para ocultar o saldo" : "Toque para mostrar o saldo"}</Text></Pressable>
          <Text style={styles.accountNumber}>Agência 0001  ·  Conta {profile?.account?.accountNumber || "—"}</Text>
          <View style={styles.balanceBottom}><Text style={styles.balanceFoot}>Banco CJ Bank</Text><Text style={styles.balanceFoot}>BRL · Reais</Text></View>
        </View>
        <SectionTitle title="O que você quer fazer?" />
        <View style={styles.quickGrid}>
          <QuickAction glyph="↗" title="Transferir" onPress={() => { setTransferMode("transfer"); setScreen("transfer"); }} />
          <QuickAction glyph="◇" title="Pix" onPress={() => { setTransferMode("pix"); setScreen("transfer"); }} />
          <QuickAction glyph="▤" title="Pagar contas" onPress={() => setScreen("payments")} />
          <QuickAction glyph="▣" title="Cartões" onPress={() => setScreen("cards")} />
          <QuickAction glyph="⌘" title="Chaves Pix" onPress={() => setScreen("pixKeys")} />
          <QuickAction glyph=")))" title="CJ Tap NFC" onPress={() => setScreen("nfc")} />
        </View>
        <SectionTitle title="Últimas movimentações" action="Ver extrato" onAction={() => setScreen("history")} />
        <View style={styles.listCard}>
          {transactions.slice(0,4).length ? transactions.slice(0,4).map(item => <TransactionRow key={String(item.id)} item={item} onPress={openTransaction} />) : <Empty text="Ainda não há movimentações nesta conta." />}
        </View>
        <View style={styles.demoNote}><Text style={styles.demoNoteTitle}>Ambiente de demonstração</Text><Text style={styles.demoNoteText}>As operações usam o ledger fictício do projeto. Nenhuma conexão é feita com bancos reais.</Text></View>
      </>
    );
  }

  function renderCards() {
    return (
      <>
        <Text style={styles.eyebrow}>PAGAMENTOS</Text><Text style={styles.screenTitle}>Meus cartões</Text>
        <Text style={styles.bodyMuted}>Cartões virtuais demonstrativos. Você pode bloquear e desbloquear a qualquer momento.</Text>
        <View style={styles.cardStack}>
          {cards.length ? cards.map(card => (
            <View key={String(card.id)} style={styles.cardItem}>
              <CardFace card={card} holder={name.toUpperCase()} />
              <View style={styles.cardActions}>
                <View style={{flex:1}}><Text style={styles.cardMeta}>•••• {card.last4} · {card.cardType === "virtual" ? "Virtual" : card.cardType}</Text><Text style={styles.cardExpiry}>Validade {card.expiresAt ? new Date(card.expiresAt).toLocaleDateString("pt-BR", {month:"2-digit",year:"2-digit"}) : "—"}</Text></View>
                <Button compact secondary={card.status === "frozen"} danger={card.status !== "frozen"} title={card.status === "frozen" ? "Desbloquear" : "Bloquear"} onPress={() => toggleCard(card)} disabled={busy} />
              </View>
            </View>
          )) : <View style={styles.emptyCard}><Text style={styles.emptyGlyph}>▣</Text><Text style={styles.sectionTitle}>Nenhum cartão ainda</Text><Text style={styles.bodyMuted}>Crie um cartão virtual para habilitar o fluxo de pagamento por NFC demonstrativo.</Text></View>}
        </View>
        <Button title={busy ? "Aguarde…" : "+ Criar cartão virtual"} onPress={createCard} disabled={busy} />
        <View style={styles.demoNote}><Text style={styles.demoNoteTitle}>Sobre este cartão</Text><Text style={styles.demoNoteText}>O cartão guarda apenas um identificador demonstrativo e os últimos quatro dígitos exibidos. Não existe PAN/CVV de rede de pagamentos nem cartão físico emitido.</Text></View>
      </>
    );
  }

  function renderTransfer() {
    return (
      <>
        <Text style={styles.eyebrow}>MOVIMENTAÇÃO</Text><Text style={styles.screenTitle}>Enviar dinheiro</Text>
        <Text style={styles.bodyMuted}>Confirme sempre o nome do destinatário e o valor antes de enviar.</Text>
        <View style={styles.segment}>
          <Pressable style={[styles.segmentItem, transferMode === "transfer" && styles.segmentActive]} onPress={() => setTransferMode("transfer")}><Text style={[styles.segmentText, transferMode === "transfer" && styles.segmentTextActive]}>Transferência</Text></Pressable>
          <Pressable style={[styles.segmentItem, transferMode === "pix" && styles.segmentActive]} onPress={() => setTransferMode("pix")}><Text style={[styles.segmentText, transferMode === "pix" && styles.segmentTextActive]}>Pix</Text></Pressable>
        </View>
        <View style={styles.formCard}>
          <Field label={transferMode === "pix" ? "Chave Pix ou identificador" : "Conta ou chave Pix de destino"} value={destination} onChangeText={setDestination} placeholder={transferMode === "pix" ? "CPF, e-mail ou chave" : "Ex.: 00002-2"} autoCapitalize="none" />
          <Field label="Valor (R$)" value={amount} onChangeText={setAmount} placeholder="0,00" keyboardType="decimal-pad" helper={"Saldo disponível: " + money(balance)} />
          <Button title={busy ? "Processando…" : "Revisar e confirmar"} onPress={submitTransfer} disabled={busy} />
        </View>
        <View style={styles.securityRow}><Text style={styles.securityIcon}>✓</Text><Text style={styles.bodyMuted}>A operação exige confirmação e usa chave de idempotência para evitar duplicação em tentativas repetidas.</Text></View>
      </>
    );
  }

  function renderNfc() {
    return (
      <>
        <Text style={styles.eyebrow}>PAGAMENTO POR APROXIMAÇÃO</Text><Text style={styles.screenTitle}>CJ Bank Tap</Text>
        <Text style={styles.bodyMuted}>Leia uma etiqueta NFC NDEF de lojista, confira os detalhes e confirme o pagamento com um cartão virtual ativo.</Text>
        <View style={styles.nfcHero}><Text style={styles.nfcGlyph}>)))</Text><Text style={styles.nfcHeroTitle}>Encoste para ler</Text><Text style={styles.nfcHeroCopy}>Use uma etiqueta NDEF criada para este laboratório.</Text></View>
        <Button title={nfcBusy ? "Aproxime a etiqueta…" : "Ler etiqueta NFC"} onPress={scanNfc} disabled={nfcBusy || busy} />
        {nfcTag ? <View style={styles.tagPreview}><Text style={styles.eyebrow}>ETIQUETA LIDA</Text><Text style={styles.sectionTitle}>{nfcTag.merchant}</Text><Text style={styles.balanceValueSmall}>{money(nfcTag.amountCents)}</Text><Text style={styles.bodyMuted}>O app nunca cobra automaticamente após a leitura. Confirme os dados exibidos no alerta do sistema.</Text></View> : null}
        <View style={styles.formCard}>
          <SectionTitle title="Gravar etiqueta de teste" />
          <Text style={styles.bodyMuted}>Grave uma etiqueta NDEF para simular um terminal de loja do Banco CJ Bank.</Text>
          <Field label="Nome do lojista" value={merchant} onChangeText={setMerchant} placeholder="Loja demonstrativa" autoCapitalize="words" />
          <Field label="Valor fixo (R$)" value={nfcAmount} onChangeText={setNfcAmount} placeholder="12,50" keyboardType="decimal-pad" />
          <Button title={nfcBusy ? "Aproxime a etiqueta…" : "Gravar etiqueta NFC"} onPress={writeNfc} disabled={nfcBusy || busy} secondary />
        </View>
        <View style={styles.warningNote}><Text style={styles.demoNoteTitle}>Limite técnico e de segurança</Text><Text style={styles.demoNoteText}>Este fluxo lê/grava dados NDEF e faz uma transação fictícia no backend. Não lê dados EMV de cartões bancários e não é uma carteira de pagamento certificada. Nunca aproxime um cartão bancário real para este teste.</Text></View>
      </>
    );
  }


  function renderPixKeys() {
    return (
      <>
        <Text style={styles.eyebrow}>PIX · GERENCIAMENTO</Text>
        <Text style={styles.screenTitle}>Minhas chaves Pix</Text>
        <Text style={styles.bodyMuted}>Crie e remova as chaves vinculadas à sua conta CJ Bank.</Text>
        <View style={styles.formCard}>
          <Text style={styles.fieldLabel}>Tipo de chave</Text>
          <View style={styles.pixKeyOptions}>
            {[
              { value: "cpf", label: "CPF" },
              { value: "email", label: "E-mail" },
              { value: "random", label: "Aleatória" }
            ].map(option => (
              <Pressable key={option.value} onPress={() => setPixKeyType(option.value)}
                style={[styles.pixKeyOption, pixKeyType === option.value && styles.pixKeyOptionActive]}>
                <Text style={[styles.pixKeyOptionText, pixKeyType === option.value && styles.pixKeyOptionTextActive]}>{option.label}</Text>
              </Pressable>
            ))}
          </View>
          <Text style={styles.helper}>O e-mail só é elegível quando confirmado pelo fluxo Google do backend. Para a demonstração, a chave aleatória é a opção mais simples.</Text>
          <Button title={busy ? "Aguarde…" : "＋ Criar chave Pix"} onPress={createPixKey} disabled={busy} />
        </View>
        <SectionTitle title="Chaves cadastradas" action="Atualizar" onAction={refresh} />
        <View style={styles.listCard}>
          {pixKeys.length ? pixKeys.map(key => (
            <View key={String(key.id)} style={styles.pixKeyRow}>
              <View style={{ flex: 1 }}>
                <Text style={styles.pixKeyType}>{String(key.type || "chave").toUpperCase()}</Text>
                <Text style={styles.pixKeyValue}>{key.value}</Text>
                <Text style={styles.pixKeyCreated}>{key.createdAt ? "Criada em " + new Date(key.createdAt).toLocaleDateString("pt-BR") : "Chave demonstrativa"}</Text>
              </View>
              <Pressable accessibilityRole="button" disabled={busy} onPress={() => confirmDeletePixKey(key)} style={styles.pixKeyDeleteButton}>
                <Text style={styles.pixKeyDelete}>Excluir</Text>
              </Pressable>
            </View>
          )) : <Empty text="Você ainda não cadastrou chaves Pix." />}
        </View>
        <View style={styles.demoNote}>
          <Text style={styles.demoNoteTitle}>Segurança</Text>
          <Text style={styles.demoNoteText}>A API controla a titularidade da chave e associa a ação ao token da sessão. O Pix desta aplicação é simulado no ledger local; não se conecta ao SPI/DICT do Banco Central.</Text>
        </View>
      </>
    );
  }

  function renderPayments() {
    return (
      <>
        <Text style={styles.eyebrow}>PAGAMENTOS</Text>
        <Text style={styles.screenTitle}>Pagar contas</Text>
        <Text style={styles.bodyMuted}>Registre um pagamento demonstrativo com confirmação explícita e chave de idempotência.</Text>
        <View style={styles.paymentHero}>
          <Text style={styles.paymentHeroGlyph}>▤</Text>
          <View style={{ flex: 1 }}>
            <Text style={styles.paymentHeroTitle}>Contas e serviços</Text>
            <Text style={styles.paymentHeroCopy}>Informe uma descrição e o valor. Esta versão não consulta código de barras nem sistemas de concessionárias.</Text>
          </View>
        </View>
        <View style={styles.formCard}>
          <Field label="Conta / serviço" value={billName} onChangeText={setBillName} placeholder="Ex.: Energia — demonstração" autoCapitalize="sentences" helper="Até 120 caracteres." />
          <Field label="Valor (R$)" value={billAmount} onChangeText={setBillAmount} placeholder="0,00" keyboardType="decimal-pad" helper={"Saldo disponível: " + money(balance)} />
          <Button title={busy ? "Processando…" : "Revisar pagamento"} onPress={submitBillPayment} disabled={busy} />
        </View>
        <View style={styles.warningNote}>
          <Text style={styles.demoNoteTitle}>Antes de confirmar</Text>
          <Text style={styles.demoNoteText}>O pagamento faz um débito no ledger fictício da conta e um crédito na conta interna de pagamentos. Nenhuma conta de energia, água, telefone ou boleto real será liquidada.</Text>
        </View>
      </>
    );
  }

  function renderHistory() {
    const visibleTransactions = statementFilter === "all"
      ? transactions
      : transactions.filter(item => item.kind === statementFilter);
    return (
      <>
        <Text style={styles.eyebrow}>CONTA DIGITAL</Text>
        <Text style={styles.screenTitle}>Extrato</Text>
        <Text style={styles.bodyMuted}>Toque em uma movimentação para consultar os detalhes.</Text>
        <View style={styles.segment}>
          {[
            { value: "all", label: "Tudo" },
            { value: "transfer", label: "Transferências" },
            { value: "payment", label: "Pagamentos" }
          ].map(option => (
            <Pressable key={option.value} style={[styles.segmentItem, statementFilter === option.value && styles.segmentActive]} onPress={() => setStatementFilter(option.value)}>
              <Text style={[styles.segmentText, statementFilter === option.value && styles.segmentTextActive]}>{option.label}</Text>
            </Pressable>
          ))}
        </View>
        <View style={styles.listCard}>
          {visibleTransactions.length ? visibleTransactions.map(item => <TransactionRow key={String(item.id)} item={item} onPress={openTransaction} />) : <Empty text="Não há movimentações neste filtro." />}
        </View>
        <Button title={busy ? "Atualizando…" : "Atualizar extrato"} secondary onPress={refresh} disabled={busy} />
        <Text style={styles.helper}>Exibindo até 50 movimentações recentes da conta.</Text>
      </>
    );
  }

  function renderProfile() {
    return (
      <>
        <Text style={styles.eyebrow}>SUA CONTA</Text><Text style={styles.screenTitle}>Perfil</Text>
        <View style={styles.profileCard}>
          <View style={styles.avatarLarge}><Text style={styles.avatarLargeText}>{name.split(/\s+/).slice(0,2).map(x=>x[0]).join("").toUpperCase()}</Text></View>
          <Text style={styles.profileName}>{name}</Text>
          <Text style={styles.bodyMuted}>Titular · Conta demonstrativa</Text>
          <View style={styles.profileLine}><Text style={styles.profileLabel}>Conta</Text><Text style={styles.profileValue}>{profile?.account?.accountNumber || "—"}</Text></View>
          <View style={styles.profileLine}><Text style={styles.profileLabel}>Situação</Text><Text style={styles.profileValue}>{profile?.account?.status === "active" ? "Ativa" : "Verificar"}</Text></View>
          <View style={styles.profileLine}><Text style={styles.profileLabel}>Cartões</Text><Text style={styles.profileValue}>{cards.length}</Text></View>
        </View>
        <View style={styles.warningNote}><Text style={styles.demoNoteTitle}>Segurança</Text><Text style={styles.demoNoteText}>O token de sessão fica no armazenamento seguro do dispositivo. Use apenas contas e dados fictícios neste projeto.</Text></View>
        <Button title="Sair da conta" onPress={logout} danger />
      </>
    );
  }

  return (
    <SafeAreaProvider>
      <SafeAreaView style={styles.appScreen}>
        <ExpoStatusBar style="dark" />
        <View style={styles.topBar}>
          <Pressable style={styles.topBrand} onPress={() => setScreen("home")}><View style={styles.brandMini}><Text style={styles.brandMiniText}>CJ</Text></View><Text style={styles.topBrandName}>CJ BANK</Text></Pressable>
          <View style={styles.topRight}><View style={styles.secureBadge}><View style={styles.liveDot}/><Text style={styles.secureBadgeText}>DEMO SEGURO</Text></View><Pressable onPress={() => setScreen("profile")}><Text style={styles.topProfile}>Perfil</Text></Pressable></View>
        </View>
        <ScrollView contentContainerStyle={styles.content} keyboardShouldPersistTaps="handled">
          {screen === "home" ? renderHome() : null}
          {screen === "cards" ? renderCards() : null}
          {screen === "pixKeys" ? renderPixKeys() : null}
          {screen === "payments" ? renderPayments() : null}
          {screen === "transfer" ? renderTransfer() : null}
          {screen === "nfc" ? renderNfc() : null}
          {screen === "history" ? renderHistory() : null}
          {screen === "profile" ? renderProfile() : null}
          {mfaRequired && pendingMfaAction ? (
            <View style={styles.formCard}>
              <SectionTitle title="Confirmação adicional de segurança" />
              <Text style={styles.bodyMuted}>A conta exige TOTP. Informe o código atual de seis dígitos; a operação será repetida com a mesma chave de idempotência.</Text>
              <Field label="Código TOTP" value={mfaCode}
                onChangeText={value => setMfaCode(String(value || "").replace(/[^0-9]/g, "").slice(0, 6))}
                placeholder="000000" keyboardType="number-pad" />
              <Button title={busy ? "Confirmando…" : "Confirmar com MFA"} onPress={submitPendingMfa} disabled={busy || mfaCode.length !== 6} />
              <Button title="Cancelar confirmação" onPress={() => { setMfaRequired(false); setMfaCode(""); setPendingMfaAction(null); }}
                disabled={busy} secondary />
            </View>
          ) : null}
        </ScrollView>
        <View style={styles.bottomBar}>
          <Tab title="Início" glyph="⌂" active={screen === "home"} onPress={() => navigate("home")} />
          <Tab title="Pix" glyph="◇" active={screen === "transfer" && transferMode === "pix"} onPress={() => { setTransferMode("pix"); navigate("transfer"); }} />
          <Tab title="Cartões" glyph="▣" active={screen === "cards"} onPress={() => navigate("cards")} />
          <Tab title="Extrato" glyph="≡" active={screen === "history"} onPress={() => navigate("history")} />
          <Tab title="Perfil" glyph="◎" active={screen === "profile"} onPress={() => navigate("profile")} />
        </View>
      </SafeAreaView>
    </SafeAreaProvider>
  );
}

function QuickAction({ glyph, title, onPress }) {
  return <Pressable style={styles.quickAction} onPress={onPress}><View style={styles.quickIcon}><Text style={styles.quickGlyph}>{glyph}</Text></View><Text style={styles.quickTitle}>{title}</Text></Pressable>;
}
function Tab({ title, glyph, active, onPress }) {
  return <Pressable style={styles.tab} onPress={onPress}><Text style={[styles.tabGlyph, active && styles.tabActive]}>{glyph}</Text><Text style={[styles.tabText, active && styles.tabTextActive]}>{title}</Text></Pressable>;
}
function Empty({ text }) {
  return <View style={styles.emptyState}><Text style={styles.emptyGlyph}>○</Text><Text style={styles.bodyMuted}>{text}</Text></View>;
}

export default function App() {
  return <BankApp />;
}

const styles = StyleSheet.create({
  appScreen: { flex: 1, backgroundColor: COLORS.bg },
  centerScreen: { flex: 1, justifyContent: "center", alignItems: "center", backgroundColor: COLORS.bg, gap: 12 },
  authScreen: { flex: 1, backgroundColor: COLORS.ink },
  authHero: { minHeight: 265, paddingHorizontal: 26, paddingTop: 24, paddingBottom: 26, overflow: "hidden" },
  brandMark: { width: 38, height: 38, borderRadius: 13, backgroundColor: COLORS.lime, justifyContent: "center", alignItems: "center" },
  brandMarkText: { color: COLORS.ink, fontSize: 22, fontWeight: "900" },
  brandTitle: { color: COLORS.white, fontWeight: "900", letterSpacing: 3, fontSize: 15, marginTop: 12 },
  brandSub: { color: "#B3C4C2", letterSpacing: 1.6, fontSize: 9, marginTop: 3 },
  heroOrb: { position: "absolute", right: -70, top: 40, width: 240, height: 240, borderRadius: 120, backgroundColor: "#0D3155", borderWidth: 1, borderColor: "#1A6A97" },
  heroHeadline: { color: COLORS.white, fontSize: 29, fontWeight: "800", lineHeight: 35, marginTop: 28, zIndex: 1 },
  heroCopy: { color: "#B4C3C3", fontSize: 12, lineHeight: 18, marginTop: 8, maxWidth: 300, zIndex: 1 },
  authPanel: { flex: 1, backgroundColor: COLORS.bg, borderTopLeftRadius: 26, borderTopRightRadius: 26 },
  authPanelContent: { flexGrow: 1, padding: 24, paddingBottom: 32 },
  screenTitle: { color: COLORS.ink, fontSize: 26, fontWeight: "800", letterSpacing: -0.8, marginBottom: 5 },
  bodyMuted: { color: COLORS.muted, fontSize: 12, lineHeight: 18 },
  field: { marginTop: 15, width: "100%" },
  fieldLabel: { fontSize: 11, color: COLORS.inkSoft, fontWeight: "700", marginBottom: 7 },
  input: { backgroundColor: COLORS.white, height: 48, paddingHorizontal: 14, borderRadius: 12, borderWidth: 1, borderColor: COLORS.line, color: COLORS.ink, fontSize: 14 },
  helper: { color: COLORS.muted, fontSize: 10, marginTop: 6, lineHeight: 15 },
  button: { backgroundColor: COLORS.ink, borderRadius: 13, minHeight: 48, alignItems: "center", justifyContent: "center", paddingHorizontal: 18, marginTop: 18 },
  buttonSecondary: { backgroundColor: COLORS.white, borderWidth: 1, borderColor: COLORS.line },
  buttonDanger: { backgroundColor: COLORS.red },
  buttonCompact: { minHeight: 36, paddingHorizontal: 12, marginTop: 0, borderRadius: 10 },
  buttonText: { color: COLORS.white, fontWeight: "800", fontSize: 13 },
  buttonTextSecondary: { color: COLORS.ink },
  buttonTextDanger: { color: COLORS.white },
  disabled: { opacity: 0.5 },
  switchAuth: { alignItems: "center", paddingTop: 17, paddingBottom: 4 },
  actionText: { fontSize: 12, fontWeight: "800", color: COLORS.green },
  demoHint: { color: COLORS.muted, textAlign: "center", fontSize: 11, marginTop: 12 },
  disclaimer: { color: "#7F8D8D", textAlign: "center", fontSize: 10, lineHeight: 15, marginTop: 15 },
  topBar: { height: 60, backgroundColor: COLORS.white, flexDirection: "row", alignItems: "center", justifyContent: "space-between", paddingHorizontal: 18, borderBottomWidth: 1, borderBottomColor: COLORS.line },
  topBrand: { flexDirection: "row", alignItems: "center", gap: 8 },
  brandMini: { height: 30, width: 30, borderRadius: 10, backgroundColor: COLORS.lime, alignItems: "center", justifyContent: "center" },
  brandMiniText: { fontSize: 17, fontWeight: "900", color: COLORS.ink },
  topBrandName: { color: COLORS.ink, fontWeight: "900", letterSpacing: 2, fontSize: 13 },
  topRight: { flexDirection: "row", alignItems: "center", gap: 12 },
  secureBadge: { flexDirection: "row", alignItems: "center", gap: 5, backgroundColor: COLORS.pale, paddingVertical: 6, paddingHorizontal: 8, borderRadius: 20 },
  secureBadgeText: { fontSize: 8, fontWeight: "900", color: COLORS.inkSoft, letterSpacing: 0.5 },
  liveDot: { backgroundColor: COLORS.green, width: 5, height: 5, borderRadius: 4 },
  topProfile: { color: COLORS.ink, fontWeight: "800", fontSize: 11 },
  content: { padding: 18, paddingBottom: 34 },
  greetingRow: { flexDirection: "row", alignItems: "center", justifyContent: "space-between", marginBottom: 18 },
  eyebrow: { color: COLORS.muted, fontSize: 9, letterSpacing: 1.5, fontWeight: "900", marginBottom: 7 },
  avatar: { width: 39, height: 39, borderRadius: 20, backgroundColor: COLORS.pale, alignItems: "center", justifyContent: "center" },
  avatarText: { fontSize: 12, fontWeight: "900", color: COLORS.ink },
  balanceCard: { backgroundColor: COLORS.ink, borderRadius: 21, padding: 20, overflow: "hidden" },
  balanceTop: { flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  balanceLabel: { fontSize: 9, letterSpacing: 1.5, color: "#C3DDF1", fontWeight: "800" },
  liveTag: { backgroundColor: "#102D4F", borderRadius: 20, paddingVertical: 5, paddingHorizontal: 8, flexDirection: "row", alignItems: "center", gap: 5 },
  liveText: { fontSize: 8, color: COLORS.lime, fontWeight: "900" },
  balanceValue: { fontSize: 31, fontWeight: "900", color: COLORS.white, marginTop: 17, letterSpacing: -1 },
  balanceValueSmall: { fontSize: 25, color: COLORS.ink, fontWeight: "900", marginTop: 10, marginBottom: 8 },
  accountNumber: { color: "#B6C4C4", fontSize: 11, marginTop: 7 },
  balanceBottom: { marginTop: 21, paddingTop: 12, borderTopColor: "#24496B", borderTopWidth: 1, flexDirection: "row", justifyContent: "space-between" },
  balanceFoot: { color: "#D4E9F7", fontSize: 10, fontWeight: "700" },
  sectionTitleRow: { flexDirection: "row", alignItems: "center", justifyContent: "space-between", marginTop: 25, marginBottom: 12 },
  sectionTitle: { fontSize: 15, fontWeight: "800", color: COLORS.ink },
  quickGrid: { flexDirection: "row", flexWrap: "wrap", justifyContent: "space-between", rowGap: 10 },
  quickAction: { width: "31.5%", backgroundColor: COLORS.white, borderRadius: 15, paddingVertical: 13, alignItems: "center", borderWidth: 1, borderColor: COLORS.line },
  quickIcon: { width: 37, height: 37, borderRadius: 12, backgroundColor: COLORS.pale, justifyContent: "center", alignItems: "center" },
  quickGlyph: { color: COLORS.ink, fontSize: 18, fontWeight: "900" },
  quickTitle: { color: COLORS.inkSoft, fontSize: 9, fontWeight: "800", textAlign: "center", marginTop: 8 },
  listCard: { backgroundColor: COLORS.white, borderWidth: 1, borderColor: COLORS.line, borderRadius: 16, paddingHorizontal: 12, marginTop: 1 },
  transactionRow: { flexDirection: "row", alignItems: "center", paddingVertical: 13, borderBottomWidth: 1, borderBottomColor: "#EEF2F0", gap: 9 },
  transactionIcon: { width: 35, height: 35, borderRadius: 12, backgroundColor: COLORS.pale, justifyContent: "center", alignItems: "center" },
  transactionOut: { backgroundColor: "#E5F2FC" },
  transactionBad: { backgroundColor: "#F7E2E3" },
  transactionIconText: { fontSize: 16, fontWeight: "900", color: COLORS.ink },
  transactionInfo: { flex: 1 },
  transactionName: { fontSize: 12, color: COLORS.ink, fontWeight: "800" },
  transactionMeta: { fontSize: 9, color: COLORS.muted, marginTop: 5 },
  transactionAmount: { fontSize: 11, color: COLORS.green, fontWeight: "900" },
  outAmount: { color: COLORS.ink },
  badAmount: { color: COLORS.red },
  demoNote: { backgroundColor: COLORS.paleBlue, borderRadius: 13, padding: 14, marginTop: 20 },
  demoNoteTitle: { color: COLORS.inkSoft, fontSize: 11, fontWeight: "900", marginBottom: 5 },
  demoNoteText: { color: COLORS.inkSoft, fontSize: 10, lineHeight: 16 },
  cardStack: { marginTop: 16, gap: 16, marginBottom: 18 },
  cardItem: { backgroundColor: COLORS.white, borderRadius: 18, padding: 10, borderWidth: 1, borderColor: COLORS.line },
  cardFace: { backgroundColor: "#08274A", height: 205, borderRadius: 15, padding: 17, overflow: "hidden" },
  cardFrozen: { backgroundColor: "#3D5369" },
  cardTop: { flexDirection: "row", justifyContent: "space-between", alignItems: "flex-start" },
  cardBrand: { color: COLORS.white, fontSize: 15, fontWeight: "900", letterSpacing: 2 },
  cardKind: { color: "#B7C7C5", fontSize: 8, letterSpacing: 1.7, marginTop: 4 },
  contactless: { color: COLORS.lime, fontSize: 20, fontWeight: "900" },
  cardChip: { width: 36, height: 27, borderRadius: 6, backgroundColor: "#8CE4FF", marginTop: 18, overflow: "hidden", justifyContent: "center" },
  chipLine: { height: 1, backgroundColor: "#27799E", marginVertical: 6 },
  cardNumber: { color: COLORS.white, fontWeight: "700", letterSpacing: 2, fontSize: 15, marginTop: 16 },
  cardBottom: { flexDirection: "row", alignItems: "flex-end", gap: 20, marginTop: 13 },
  cardCaption: { color: "#A9C8DD", fontSize: 7, letterSpacing: 1.2, fontWeight: "800" },
  cardHolder: { color: COLORS.white, fontSize: 9, fontWeight: "800", marginTop: 4, maxWidth: 160 },
  cardCircleA: { position: "absolute", right: -37, top: -100, width: 145, height: 145, borderRadius: 80, borderWidth: 1, borderColor: "#28618A" },
  cardCircleB: { position: "absolute", right: -57, top: -80, width: 145, height: 145, borderRadius: 80, borderWidth: 1, borderColor: "#426164" },
  cardActions: { flexDirection: "row", alignItems: "center", paddingHorizontal: 5, paddingTop: 13, paddingBottom: 5, gap: 8 },
  cardMeta: { color: COLORS.ink, fontSize: 11, fontWeight: "800" },
  cardExpiry: { color: COLORS.muted, fontSize: 9, marginTop: 4 },
  emptyCard: { borderWidth: 1, borderColor: COLORS.line, borderStyle: "dashed", borderRadius: 18, backgroundColor: COLORS.white, padding: 25, alignItems: "center", gap: 8 },
  emptyGlyph: { color: "#91A3A0", fontSize: 28, fontWeight: "300", textAlign: "center", paddingVertical: 4 },
  segment: { flexDirection: "row", backgroundColor: "#E5EBE7", padding: 4, borderRadius: 13, marginTop: 21 },
  segmentItem: { flex: 1, alignItems: "center", justifyContent: "center", paddingVertical: 11, borderRadius: 10 },
  segmentActive: { backgroundColor: COLORS.white },
  segmentText: { color: COLORS.muted, fontSize: 11, fontWeight: "800" },
  segmentTextActive: { color: COLORS.ink },
  formCard: { backgroundColor: COLORS.white, padding: 16, borderWidth: 1, borderColor: COLORS.line, borderRadius: 18, marginTop: 16 },
  securityRow: { flexDirection: "row", gap: 9, marginTop: 18, alignItems: "flex-start" },
  securityIcon: { color: COLORS.green, fontWeight: "900", fontSize: 15 },
  nfcHero: { backgroundColor: COLORS.ink, borderRadius: 20, padding: 26, marginVertical: 20, alignItems: "center" },
  nfcGlyph: { color: COLORS.lime, fontSize: 40, fontWeight: "900", letterSpacing: -5 },
  nfcHeroTitle: { color: COLORS.white, fontSize: 18, fontWeight: "900", marginTop: 15 },
  nfcHeroCopy: { color: "#B8C7C6", fontSize: 11, marginTop: 7, textAlign: "center", lineHeight: 17 },
  tagPreview: { backgroundColor: COLORS.pale, padding: 16, borderRadius: 15, marginTop: 15 },
  warningNote: { backgroundColor: "#FFF0D8", borderRadius: 13, padding: 14, marginTop: 18 },
  emptyState: { padding: 20, alignItems: "center", gap: 8 },
  bottomBar: { minHeight: 64, paddingBottom: Platform.OS === "ios" ? 2 : 2, backgroundColor: COLORS.white, borderTopWidth: 1, borderTopColor: COLORS.line, flexDirection: "row", alignItems: "center", justifyContent: "space-around" },
  tab: { flex: 1, minHeight: 58, alignItems: "center", justifyContent: "center", gap: 4 },
  tabGlyph: { color: "#8C9B99", fontSize: 19, fontWeight: "700" },
  tabActive: { color: COLORS.green },
  tabText: { color: "#8C9B99", fontSize: 8, fontWeight: "800" },
  tabTextActive: { color: COLORS.green },
  profileCard: { backgroundColor: COLORS.white, borderRadius: 18, borderWidth: 1, borderColor: COLORS.line, padding: 18, marginTop: 20, alignItems: "center" },
  avatarLarge: { width: 68, height: 68, borderRadius: 34, backgroundColor: COLORS.pale, alignItems: "center", justifyContent: "center" },
  avatarLargeText: { color: COLORS.ink, fontWeight: "900", fontSize: 20 },
  profileName: { color: COLORS.ink, fontSize: 16, fontWeight: "900", marginTop: 12 },
  profileLine: { flexDirection: "row", alignItems: "center", justifyContent: "space-between", borderTopWidth: 1, borderTopColor: COLORS.line, paddingVertical: 13, marginTop: 10, width: "100%" },
  profileLabel: { color: COLORS.muted, fontSize: 11 },
  profileValue: { color: COLORS.ink, fontSize: 11, fontWeight: "800" },
  authLogo: { width: 270, height: 135, alignSelf: "flex-start", marginLeft: -10, marginBottom: 8 },
  balanceVisibility: { color: "#A9CBE3", fontSize: 10, fontWeight: "700", marginTop: 5 },
  pixKeyOptions: { flexDirection: "row", gap: 8, marginTop: 10 },
  pixKeyOption: { flex: 1, borderWidth: 1, borderColor: COLORS.line, borderRadius: 12, backgroundColor: COLORS.white, paddingVertical: 12, alignItems: "center" },
  pixKeyOptionActive: { borderColor: COLORS.lime, backgroundColor: COLORS.pale },
  pixKeyOptionText: { color: COLORS.muted, fontSize: 11, fontWeight: "800" },
  pixKeyOptionTextActive: { color: COLORS.ink },
  pixKeyRow: { flexDirection: "row", alignItems: "center", paddingVertical: 15, borderBottomWidth: 1, borderBottomColor: COLORS.line, gap: 10 },
  pixKeyType: { color: COLORS.inkSoft, fontSize: 9, fontWeight: "900", letterSpacing: 1.2, marginBottom: 5 },
  pixKeyValue: { color: COLORS.ink, fontSize: 12, fontWeight: "800" },
  pixKeyCreated: { color: COLORS.muted, fontSize: 9, marginTop: 5 },
  pixKeyDeleteButton: { paddingVertical: 9, paddingHorizontal: 11, borderRadius: 10, backgroundColor: "#FFF0F2" },
  pixKeyDelete: { color: COLORS.red, fontSize: 10, fontWeight: "900" },
  paymentHero: { flexDirection: "row", alignItems: "center", gap: 14, backgroundColor: COLORS.ink, borderRadius: 18, padding: 18, marginTop: 20 },
  paymentHeroGlyph: { color: COLORS.lime, fontSize: 28, fontWeight: "900" },
  paymentHeroTitle: { color: COLORS.white, fontSize: 14, fontWeight: "900" },
  paymentHeroCopy: { color: "#C3DDF1", fontSize: 10, lineHeight: 15, marginTop: 5 }

});
