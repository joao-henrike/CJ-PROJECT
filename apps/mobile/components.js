import React from "react";
import { Pressable, Text, TextInput, View } from "react-native";
import styles from "./styles";
const { money } = require("./formatting");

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

function QuickAction({ glyph, title, onPress }) {
  return <Pressable accessibilityRole="button" accessibilityLabel={title} style={styles.quickAction} onPress={onPress}><View style={styles.quickIcon}><Text style={styles.quickGlyph}>{glyph}</Text></View><Text style={styles.quickTitle}>{title}</Text></Pressable>;
}
function Tab({ title, glyph, active, onPress }) {
  return <Pressable accessibilityRole="tab" accessibilityState={{ selected: active }} style={styles.tab} onPress={onPress}><Text style={[styles.tabGlyph, active && styles.tabActive]}>{glyph}</Text><Text style={[styles.tabText, active && styles.tabTextActive]}>{title}</Text></Pressable>;
}
function Empty({ text }) {
  return <View style={styles.emptyState}><Text style={styles.emptyGlyph}>○</Text><Text style={styles.bodyMuted}>{text}</Text></View>;
}

export { Button, Field, SectionTitle, CardFace, TransactionRow, QuickAction, Tab, Empty };
