# Week 13：Lean 數學證明學習心得

這份筆記記錄我在 Week 13 結合 **AI** 與 **`lean-minilib`** 學習 Lean 4 數學證明的過程與心得。比起死背語法或 tactic，這週對我來說最大的收穫是徹底弄懂兩件事：

1. **Lean 到底在證明什麼？**
2. **為什麼寫出那樣的程式碼，就算證明完畢？**

---

## 一、 我已經學會了什麼

經過本週的實作與練習，我理解到 Lean 不只是一個函數式程式語言，更是一個基於**依賴型別理論（Dependent Type Theory）**的**互動式定理證明器（Interactive Theorem Prover）**。

它的核心靈魂是 **Curry-Howard 對應（Curry-Howard Correspondence）**：
> **命題即型別（Propositions as Types），證明即程式（Proofs as Programs）。**

這代表在 Lean 裡寫一個數學證明，本質上就是在構造一個「型別正確的項（term）」：
- **命題 $P$** 對應到一個型別 `P : Prop`。
- **$P$ 的證明 $p$** 對應到該型別的一個具體值 `p : P`。
- 只要我們能構造出這個項，且通過 Lean 型別檢查器的驗證，就代表這個數學陳述在形式邏輯系統下是完全成立的。

---

## 二、 Lean 證明到底在證明什麼？

Lean 證明的不是單純的「數值計算結果」，而是**數學陳述（statement）在給定公理系統下的邏輯必然性**。

例如：
- 「對所有自然數 $n, m$，$n + m = m + n$」（加法交換律）
- 「若 $P \to Q$ 且 $P$ 成立，則 $Q$ 成立」（Modus Ponens / 假言推理）
- 「合取交換律：$P \land Q \to Q \land P$」
- 「列表的長度與反轉等結構性質」

### 簡單範例對照（Term Mode 與 Tactic Mode）

```lean
-- 1. 證明 1 + 1 = 2（利用定義相等 rfl 直接構造證明項）
example : 1 + 1 = 2 := rfl

-- 2. 命題邏輯：若 P ∧ Q 成立，則 Q ∧ P 成立（直接用建構子構造項）
theorem and_swap (P Q : Prop) (h : P ∧ Q) : Q ∧ P :=
  ⟨h.right, h.left⟩

-- 3. 自然數加法交換律（使用 by 進入 tactic mode 逐步建構證明）
theorem add_comm_demo (n m : Nat) : n + m = m + n := by
  induction n with
  | zero => simp
  | succ n ih => simp [Nat.add_succ, ih]