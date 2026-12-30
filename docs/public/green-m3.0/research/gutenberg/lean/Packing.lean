import Init

namespace Packing

-- μg, mm, g/m². 1 mm² of paper at 1 g/m² weighs 1 μg.
def gram : Nat := 1_000_000
def kg : Nat := 1000 * gram
def tare : Nat := 400 * gram
def limit : Nat := 12 * kg
def book (g : Nat) := 60 * 210 * 297 * g + 110 * gram
def capacity (g : Nat) := min (200 / 10) ((limit - tare) / book g)

-- Used only for positive numerators and denominators.
def ceilPos (a d : Nat) := (a - 1) / d + 1
def boxes (n g : Nat) := ceilPos n (capacity g)
def lastBox (n g : Nat) := (n - 1) % capacity g + 1
def gross (n g : Nat) := n * book g + boxes n g * tare
def billedKg (n g : Nat) := ceilPos (gross n g) kg
def penalty (b : Nat) := if 8 < b then 233 else 0
def price (n g : Nat) := 10 * n + 7 + 5 * boxes n g + billedKg n g + penalty (boxes n g)

theorem bookPos (g : Nat) : 0 < book g := Nat.add_pos_right _ (by decide : 0 < 110 * gram)

theorem bookMono {g h : Nat} (gh : g ≤ h) : book g ≤ book h :=
  Nat.add_le_add_right (Nat.mul_le_mul_left _ gh) _

-- The book fits horizontally. The two inequalities characterize every legal stack.
theorem capacitySpec (g m : Nat) : m ≤ capacity g ↔
    220 ≤ (230 : Nat) ∧ 310 ≤ (320 : Nat) ∧ m * 10 ≤ 200 ∧ m * book g + tare ≤ limit := by
  have height := Nat.le_div_iff_mul_le (x := m) (y := 200) (by decide : 0 < 10)
  have mass := (Nat.le_div_iff_mul_le (x := m) (y := limit - tare) (bookPos g)).trans
    (Nat.le_sub_iff_add_le (by decide : tare ≤ limit))
  constructor
  · intro bound
    have p := Nat.le_min.mp bound
    exact ⟨by decide, by decide, height.mp p.1, mass.mp p.2⟩
  · rintro ⟨_, _, a, b⟩
    exact Nat.le_min.mpr ⟨height.mpr a, mass.mpr b⟩

theorem capacityAnti {g h : Nat} (gh : g ≤ h) : capacity h ≤ capacity g :=
  Nat.le_min.mpr ⟨Nat.min_le_left _ _, Nat.le_trans (Nat.min_le_right _ _)
    (Nat.div_le_div_left (bookMono gh) (bookPos g))⟩

theorem capacityPos {h : Nat} (hu : h ≤ 179) : 0 < capacity h :=
  Nat.lt_of_lt_of_le (by decide : 0 < capacity 179) (capacityAnti hu)

-- Upward rounding is the LEAST k with a ≤ k*d.
theorem ceilSpec {a d : Nat} (ha : 0 < a) (hd : 0 < d) (k : Nat) :
    ceilPos a d ≤ k ↔ a ≤ k * d :=
  Nat.succ_le_iff.trans ((Nat.div_lt_iff_lt_mul hd).trans (by
    change a - 1 + 1 ≤ k * d ↔ a ≤ k * d
    rw [Nat.sub_add_cancel ha]))

theorem boxesSpec {n g : Nat} (hn : 0 < n) (gu : g ≤ 179) (b : Nat) :
    boxes n g ≤ b ↔ n ≤ b * capacity g := ceilSpec hn (capacityPos gu) b

theorem filling {n g : Nat} (hn : 0 < n) (gu : g ≤ 179) :
    0 < lastBox n g ∧ lastBox n g ≤ capacity g ∧
    capacity g * (boxes n g - 1) + lastBox n g = n := by
  refine ⟨Nat.zero_lt_succ _, Nat.succ_le_of_lt (Nat.mod_lt _ (capacityPos gu)), ?_⟩
  unfold boxes ceilPos lastBox
  rw [Nat.add_sub_cancel, ← Nat.add_assoc, Nat.div_add_mod, Nat.sub_add_cancel hn]

theorem billedSpec {n g : Nat} (hn : 0 < n) (k : Nat) :
    billedKg n g ≤ k ↔ gross n g ≤ k * kg :=
  ceilSpec (Nat.add_pos_left (Nat.mul_pos hn (bookPos g)) _) (by decide : 0 < kg) k

theorem penaltyMono {a b : Nat} (ab : a ≤ b) : penalty a ≤ penalty b := by
  unfold penalty
  split
  · next ha =>
      split
      · exact Nat.le_refl _
      · next hb => exact False.elim (hb (Nat.lt_of_lt_of_le ha ab))
  · exact Nat.zero_le _

-- No restriction on the positive order size is needed. In particular n = 1..160.
theorem tariffMonotone {n g h : Nat} (hn : 0 < n) (gh : g ≤ h) (hu : h ≤ 179) :
    capacity h ≤ capacity g ∧ boxes n g ≤ boxes n h ∧ billedKg n g ≤ billedKg n h ∧
    price n g ≤ price n h := by
  have hc := capacityAnti gh
  have hb : boxes n g ≤ boxes n h :=
    Nat.add_le_add_right (Nat.div_le_div_left hc (capacityPos hu)) 1
  have hw : gross n g ≤ gross n h := Nat.add_le_add
    (Nat.mul_le_mul_left n (bookMono gh)) (Nat.mul_le_mul_right tare hb)
  have hk : billedKg n g ≤ billedKg n h :=
    (billedSpec hn _).mpr (Nat.le_trans hw ((billedSpec hn _).mp (Nat.le_refl (billedKg n h))))
  exact ⟨hc, hb, hk, Nat.add_le_add (Nat.add_le_add
    (Nat.add_le_add_left (Nat.mul_le_mul_left 5 hb) _) hk) (penaltyMono hb)⟩

-- Only for the contrast experiment. A.1 never sums individually rounded weights.
def separatelyRounded (n g : Nat) :=
  (boxes n g - 1) * ceilPos (capacity g * book g + tare) kg +
    ceilPos (lastBox n g * book g + tare) kg

theorem plateau :
    130 < (131 : Nat) ∧ book 130 < book 131 ∧
    capacity 130 = 19 ∧ capacity 131 = 19 ∧ boxes 120 130 = 7 ∧ boxes 120 131 = 7 ∧
    price 120 130 = 1317 ∧ price 120 131 = 1317 ∧
    ¬ (price 120 130 < price 120 131) := by decide

theorem roundingDiffers :
    gross 120 130 = 74_378_320_000 ∧ billedKg 120 130 = 75 ∧
    separatelyRounded 120 130 = 76 := by decide

theorem surchargeStep :
    lastBox 120 177 = 15 ∧ capacity 177 = 15 ∧ boxes 120 177 = 8 ∧ price 120 177 = 1343 ∧
    lastBox 120 178 = 8 ∧ capacity 178 = 14 ∧ boxes 120 178 = 9 ∧ price 120 178 = 1582 := by decide

#print axioms capacitySpec
#print axioms capacityAnti
#print axioms ceilSpec
#print axioms boxesSpec
#print axioms filling
#print axioms billedSpec
#print axioms tariffMonotone
#print axioms plateau
#print axioms roundingDiffers
#print axioms surchargeStep

end Packing
