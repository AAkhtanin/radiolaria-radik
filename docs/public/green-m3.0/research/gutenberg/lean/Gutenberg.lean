import Packing

namespace Gutenberg
open Packing

abbrev Density (g : Nat) := 130 ≤ g ∧ g ≤ 179
abbrev Order (n g : Nat) := 1 ≤ n ∧ n ≤ 160 ∧ Density g
abbrev Middle (n : Nat) := 116 ≤ n ∧ n ≤ 139
abbrev Rule (n g : Nat) := n ≤ 115 ∨ (n ≤ 139 ∧ boxes n g ≤ 8)
abbrev Good (n g : Nat) := boxes n g ≤ 8 ∧ price n g ≤ 1530
abbrev Bad (n g : Nat) := 8 < boxes n g ∧ 1534 ≤ price n g

variable {n m g h : Nat}

-- Increase the order, holding paper density fixed.
theorem orderMono (nm : n ≤ m) (g : Nat) :
    boxes n g ≤ boxes m g ∧ price n g ≤ price m g := by
  have b : boxes n g ≤ boxes m g :=
    Nat.add_le_add_right (Nat.div_le_div_right (Nat.sub_le_sub_right nm 1)) 1
  have w : gross n g ≤ gross m g :=
    Nat.add_le_add (Nat.mul_le_mul_right _ nm) (Nat.mul_le_mul_right _ b)
  have k : billedKg n g ≤ billedKg m g :=
    Nat.add_le_add_right (Nat.div_le_div_right (Nat.sub_le_sub_right w 1)) 1
  have base := Nat.add_le_add_right (Nat.mul_le_mul_left 10 nm) 7
  exact ⟨b, Nat.add_le_add (Nat.add_le_add (Nat.add_le_add base
    (Nat.mul_le_mul_left 5 b)) k) (penaltyMono b)⟩

-- Compose the new order lemma with Packing's density lemma.
theorem rectangle (pos : 0 < n) (nm : n ≤ m) (gh : g ≤ h) (hu : h ≤ 179) :
    boxes n g ≤ boxes m h ∧ price n g ≤ price m h := by
  have a := tariffMonotone pos gh hu
  have b := orderMono nm h
  exact ⟨Nat.le_trans a.2.1 b.1, Nat.le_trans a.2.2.2 b.2⟩

theorem descend (pos : 0 < n) (nm : n ≤ m) (gh : g ≤ h) (hu : h ≤ 179)
    (right : Good m h) : Good n g := by
  have r := rectangle pos nm gh hu
  exact ⟨Nat.le_trans r.1 right.1, Nat.le_trans r.2 right.2⟩

theorem ascend (pos : 0 < n) (nm : n ≤ m) (gh : g ≤ h) (hu : h ≤ 179)
    (left : Bad n g) : Bad m h := by
  have r := rectangle pos nm gh hu
  exact ⟨Nat.lt_of_lt_of_le left.1 r.1, Nat.le_trans left.2 r.2⟩

-- A strip [a,b] needs just two corners, evaluated by Lean's kernel.
abbrev Corners (a b t : Nat) :=
  0 < a ∧ Density t ∧ Density (t+1) ∧ Good b t ∧ Bad a (t+1)

theorem strips :
    Corners 116 120 177 ∧ Corners 121 128 164 ∧
    Corners 129 136 152 ∧ Corners 137 139 142 := by decide

-- Only queried on the middle band. t is the LAST accepted density.
def cutoff (n : Nat) :=
  if n ≤ 120 then 177 else if n ≤ 128 then 164 else if n ≤ 136 then 152 else 142

theorem narrow {a b t : Nat} (corner : Corners a b t) (an : a ≤ n) (nb : n ≤ b) :
    Corners n n t := by
  obtain ⟨pos, d, e, good, bad⟩ := corner
  have p := Nat.lt_of_lt_of_le pos an
  exact ⟨p, d, e, descend p nb (Nat.le_refl _) d.2 good,
    ascend pos an (Nat.le_refl _) e.2 bad⟩

theorem adjacent (mid : Middle n) : Corners n n (cutoff n) := by
  unfold cutoff
  split
  · next h => exact narrow strips.1 mid.1 h
  · next a =>
    split
    · next h => exact narrow strips.2.1 (Nat.lt_of_not_le a) h
    · next b =>
      split
      · next h => exact narrow strips.2.2.1 (Nat.lt_of_not_le b) h
      · next c => exact narrow strips.2.2.2 (Nat.lt_of_not_le c) mid.2

theorem partition (mid : Middle n) (d : Density g) :
    (g ≤ cutoff n ∧ Good n g) ∨ (cutoff n < g ∧ Bad n g) := by
  obtain ⟨pos, u, _, good, bad⟩ := adjacent mid
  rcases Nat.lt_or_ge (cutoff n) g with gt | le
  · exact .inr ⟨gt, ascend pos (Nat.le_refl _) (Nat.succ_le_of_lt gt) d.2 bad⟩
  · exact .inl ⟨le, descend pos (Nat.le_refl _) le u.2 good⟩

theorem densityBoundary (mid : Middle n) (d : Density g) :
    (boxes n g ≤ 8 ↔ g ≤ cutoff n) ∧ (price n g ≤ 1530 ↔ g ≤ cutoff n) := by
  rcases partition mid d with ⟨le, b, p⟩ | ⟨gt, b, p⟩
  · exact ⟨⟨fun _ => le, fun _ => b⟩, ⟨fun _ => le, fun _ => p⟩⟩
  · have reject := Nat.lt_of_lt_of_le (by decide : 1530 < 1534) p
    exact ⟨⟨fun h => False.elim (Nat.not_le.mpr b h), fun h => False.elim (Nat.not_le.mpr gt h)⟩,
      ⟨fun h => False.elim (Nat.not_le.mpr reject h), fun h => False.elim (Nat.not_le.mpr gt h)⟩⟩

-- Unlike the grid statement, this bound needs no upper bound on the order.
theorem gap (pos : 0 < n) (d : Density g) :
    (Rule n g ∧ price n g ≤ 1530) ∨ (¬ Rule n g ∧ 1534 ≤ price n g) := by
  rcases Nat.lt_or_ge 115 n with lo | small
  · rcases Nat.lt_or_ge 139 n with hi | top
    · have bound := (rectangle (by decide : 0 < 140) hi d.1 d.2).2
      have outside : ¬ Rule n g :=
        fun rule => rule.elim (Nat.not_le.mpr lo) (fun r => Nat.not_le.mpr hi r.1)
      exact .inr ⟨outside, Nat.le_trans (by decide : 1534 ≤ price 140 130) bound⟩
    · rcases partition ⟨lo,top⟩ d with ⟨_, b, p⟩ | ⟨_, b, p⟩
      · exact .inl ⟨.inr ⟨top,b⟩, p⟩
      · exact .inr ⟨fun rule => rule.elim (Nat.not_le.mpr lo)
          (fun r => Nat.not_le.mpr b r.2), p⟩
  · have bound := (rectangle pos small d.2 (Nat.le_refl 179)).2
    exact .inl ⟨.inl small, Nat.le_trans bound (by decide : price 115 179 ≤ 1530)⟩

-- The requested statement in whole euros.
theorem zh2_02 (valid : Order n g) :
    price n g ≤ 1530 ↔ n ≤ 115 ∨ (n ≤ 139 ∧ boxes n g ≤ 8) := by
  rcases gap valid.1 valid.2.2 with ⟨rule, p⟩ | ⟨outside, p⟩
  · exact ⟨fun _ => rule, fun _ => p⟩
  · have reject := Nat.lt_of_lt_of_le (by decide : 1530 < 1534) p
    exact ⟨fun h => False.elim (Nat.not_le.mpr reject h), fun h => False.elim (outside h)⟩

-- An inclusive ceiling expressed in cents. No floor or floating point division.
abbrev Matches (L : Nat) := ∀ i j, Order i j → (price i j * 100 ≤ L ↔ Rule i j)

theorem centConversion (n g euros : Nat) :
    price n g * 100 ≤ euros * 100 ↔ price n g ≤ euros :=
  Nat.mul_le_mul_right_iff (by decide : 0 < 100)

theorem extremal :
    (Order 139 142 ∧ Rule 139 142 ∧ price 139 142 * 100 = 153000) ∧
    (Order 140 130 ∧ ¬ Rule 140 130 ∧ price 140 130 * 100 = 153400) := by decide

-- Universal equivalence on the full grid holds precisely on [153000,153400).
theorem exactLimits (L : Nat) : Matches L ↔ 153000 ≤ L ∧ L < 153400 := by
  constructor
  · intro agrees
    obtain ⟨⟨a, ra, ea⟩, ⟨b, rb, eb⟩⟩ := extremal
    have yes := (agrees 139 142 a).mpr ra
    have no : ¬ price 140 130 * 100 ≤ L := fun h => rb ((agrees 140 130 b).mp h)
    rw [ea] at yes
    rw [eb] at no
    exact ⟨yes, Nat.lt_of_not_le no⟩
  · rintro ⟨lo, hi⟩ i j valid
    rcases gap valid.1 valid.2.2 with ⟨rule, p⟩ | ⟨outside, p⟩
    · exact ⟨fun _ => rule, fun _ => Nat.le_trans (Nat.mul_le_mul_right 100 p) lo⟩
    · have reject := Nat.lt_of_lt_of_le hi (Nat.mul_le_mul_right 100 p)
      exact ⟨fun h => False.elim (Nat.not_le.mpr reject h), fun h => False.elim (outside h)⟩

-- A witness pair for EACH order, not merely two examples on the whole grid.
theorem splitWitness (mid : Middle n) :
    ∃ g h, Density g ∧ Density h ∧ h = g + 1 ∧
      price n g ≤ 1530 ∧ 1530 < price n h ∧ boxes n g ≤ 8 ∧ 8 < boxes n h := by
  obtain ⟨_, d, e, ⟨a,p⟩, ⟨b,q⟩⟩ := adjacent mid
  exact ⟨cutoff n, cutoff n + 1, d, e, rfl, p,
    Nat.lt_of_lt_of_le (by decide : 1530 < 1534) q, a, b⟩

theorem middleAnswer (mid : Middle n) (d : Density g) :
    price n g ≤ 1530 ↔ boxes n g ≤ 8 :=
  (densityBoundary mid d).2.trans (densityBoundary mid d).1.symm

-- F may have any codomain. Equality of observations must settle the budget verdict.
variable {A : Type}
def Enough (n : Nat) (F : Nat → A) :=
  ∀ g h, Density g → Density h → F g = F h → (price n g ≤ 1530 ↔ price n h ≤ 1530)

theorem enoughIff (mid : Middle n) (F : Nat → A) :
    Enough n F ↔
    ∀ g h, Density g → Density h → F g = F h → (boxes n g ≤ 8 ↔ boxes n h ≤ 8) := by
  constructor
  · intro ok i j a b eq
    exact (middleAnswer mid a).symm.trans ((ok i j a b eq).trans (middleAnswer mid b))
  · intro ok i j a b eq
    exact (middleAnswer mid a).trans ((ok i j a b eq).trans (middleAnswer mid b).symm)

theorem mustDistinguish (mid : Middle n) {F : Nat → A} (ok : Enough n F) :
    F (cutoff n) ≠ F (cutoff n + 1) := by
  obtain ⟨_, d, e, good, bad⟩ := adjacent mid
  intro eq
  exact Nat.not_le.mpr bad.1 (((enoughIff mid F).mp ok _ _ d e eq).mp good.1)

def eight (n g : Nat) : Bool := decide (boxes n g ≤ 8)

theorem oneBit (mid : Middle n) :
    Enough n (eight n) ∧ eight n (cutoff n) = true ∧ eight n (cutoff n + 1) = false := by
  obtain ⟨_, _, _, good, bad⟩ := adjacent mid
  refine ⟨(enoughIff mid _).mpr ?_, decide_eq_true_iff.mpr good.1,
    decide_eq_false_iff_not.mpr (Nat.not_le.mpr bad.1)⟩
  intro i j _ _ eq
  exact decide_eq_true_iff.symm.trans ((Bool.eq_iff_iff.mp eq).trans decide_eq_true_iff)

-- Contradictions used by the three separate negative control files.
theorem counterexamples :
    (Order 115 179 ∧ boxes 115 179 = 9 ∧ price 115 179 = 1529 ∧
      ¬ (price 115 179 ≤ 1530 ↔ boxes 115 179 ≤ 8)) ∧
    (Order 139 142 ∧ boxes 139 142 = 8 ∧ price 139 142 = 1530 ∧
      ¬ (price 139 142 ≤ 1530 ↔ (139 ≤ 115 ∨ (139 ≤ 139 ∧ boxes 139 142 < 8)))) ∧
    (Order 140 130 ∧ boxes 140 130 = 8 ∧ price 140 130 = 1534 ∧
      ¬ (price 140 130 * 100 ≤ 153400 ↔ Rule 140 130)) := by decide

-- The original Packing file itself prints ten reports. Complete its list here.
#print axioms Packing.bookPos
#print axioms Packing.bookMono
#print axioms Packing.capacityPos
#print axioms Packing.penaltyMono

#print axioms orderMono
#print axioms rectangle
#print axioms descend
#print axioms ascend
#print axioms strips
#print axioms narrow
#print axioms adjacent
#print axioms partition
#print axioms densityBoundary
#print axioms gap
#print axioms zh2_02
#print axioms centConversion
#print axioms extremal
#print axioms exactLimits
#print axioms splitWitness
#print axioms middleAnswer
#print axioms enoughIff
#print axioms mustDistinguish
#print axioms oneBit
#print axioms counterexamples

end Gutenberg
