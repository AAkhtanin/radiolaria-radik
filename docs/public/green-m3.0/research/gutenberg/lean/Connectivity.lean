import Init

namespace Connectivity

variable {Row Col Value : Type}
variable (v : Row → Col → Value) (S T : Col → Prop)

def Common (S T : Col → Prop) (i : Col) := S i ∧ T i

def Same (v : Row → Col → Value) (S : Col → Prop) (x y : Row) :=
  ∀ i, S i → v x i = v y i

def Step (v : Row → Col → Value) (S T : Col → Prop) (x y : Row) :=
  Same v S x y ∨ Same v T x y

-- Only finite chains. A single row is connected to itself.
inductive Chain (v : Row → Col → Value) (S T : Col → Prop) : Row → Row → Prop where
  | refl (x) : Chain v S T x x
  | extend {x y z} : Chain v S T x y → Step v S T y z → Chain v S T x z

def Sufficient (v : Row → Col → Value) (S : Col → Prop) (f : Row → Bool) :=
  ∀ x y, Same v S x y → f x = f y

def Transfer (v : Row → Col → Value) (S T : Col → Prop) :=
  ∀ f : Row → Bool, Sufficient v S f → Sufficient v T f → Sufficient v (Common S T) f

def Connected (v : Row → Col → Value) (S T : Col → Prop) :=
  ∀ x y, Same v (Common S T) x y → Chain v S T x y

variable {v S T} {x y z : Row}

theorem stepReverse (h : Step v S T x y) : Step v S T y x :=
  h.elim (fun a => Or.inl fun i hi => (a i hi).symm)
    (fun b => Or.inr fun i hi => (b i hi).symm)

theorem append (xy : Chain v S T x y) (yz : Chain v S T y z) : Chain v S T x z := by
  induction yz with
  | refl => exact xy
  | extend _ edge ih => exact .extend ih edge

-- Every step preserves each common field. A chain cannot leave the common class.
theorem staysInside (path : Chain v S T x y) : Same v (Common S T) x y := by
  induction path with
  | refl => exact fun _ _ => rfl
  | extend _ edge ih =>
    intro i hi
    exact (ih i hi).trans (edge.elim (fun a => a i hi.1) (fun b => b i hi.2))

theorem constantOnChain {f : Row → Bool} (s : Sufficient v S f) (t : Sufficient v T f)
    (path : Chain v S T x y) : f x = f y := by
  induction path with
  | refl => rfl
  | extend _ edge ih => exact ih.trans (edge.elim (s _ _) (t _ _))

theorem transferOfConnected (h : Connected v S T) : Transfer v S T :=
  fun _ s t a b hab => constantOnChain s t (h a b hab)

-- The characteristic function of a component separates it from all other components.
theorem connectedOfTransfer
    (mark : ∀ a, ∃ f : Row → Bool, ∀ b, f b = true ↔ Chain v S T a b)
    (h : Transfer v S T) : Connected v S T := by
  intro a b hab
  obtain ⟨f, spec⟩ := mark a
  have stable : ∀ i j, Step v S T i j → f i = f j := by
    intro i j e
    exact Bool.eq_iff_iff.mpr
      ⟨fun hi => (spec j).mpr (.extend ((spec i).mp hi) e),
       fun hj => (spec i).mpr (.extend ((spec j).mp hj) (stepReverse e))⟩
  have equal := h f (fun i j u => stable i j (.inl u)) (fun i j u => stable i j (.inr u)) a b hab
  exact (spec b).mp (equal.symm.trans ((spec a).mpr (.refl a)))

-- An optional generalization without a finite list or an equality algorithm.
theorem criterion (v : Row → Col → Value) (S T : Col → Prop) :
    Transfer v S T ↔ Connected v S T := by
  classical
  refine ⟨connectedOfTransfer ?_, transferOfConnected⟩
  intro a
  exact ⟨fun b => decide (Chain v S T a b), fun b => decide_eq_true_iff⟩

-- Constructive finite version. Allow intermediate rows in the list, one at a time.
def Via (v : Row → Col → Value) (S T : Col → Prop) : List Row → Row → Row → Prop
  | [], i, j => Step v S T i j
  | k :: ks, i, j => Via v S T ks i j ∨ (Via v S T ks i k ∧ Via v S T ks k j)

@[instance_reducible] def viaDec (v : Row → Col → Value) (S T : Col → Prop)
    [edge : DecidableRel (Step v S T)] :
    (rows : List Row) → DecidableRel (Via v S T rows)
  | [] => fun i j => edge i j
  | _ :: ks => fun i j => by
    letI : DecidableRel (Via v S T ks) := viaDec v S T ks
    unfold Via
    infer_instance

theorem direct {rows : List Row} (e : Step v S T x y) : Via v S T rows x y := by
  induction rows with
  | nil => exact e
  | cons _ _ ih => exact Or.inl ih

theorem pivot {rows : List Row} (mem : z ∈ rows) (xz : Via v S T rows x z)
    (zy : Via v S T rows z y) : Via v S T rows x y := by
  induction rows generalizing x y with
  | nil => cases mem
  | cons k ks ih =>
    change Via v S T ks x z ∨ (_ ∧ _) at xz
    change Via v S T ks z y ∨ (_ ∧ _) at zy
    rcases List.mem_cons.mp mem with eq | mem
    · subst k
      exact Or.inr ⟨xz.elim id And.left, zy.elim id And.right⟩
    · rcases xz with xz | ⟨xk,kz⟩ <;> rcases zy with zy | ⟨zk,ky⟩
      · exact Or.inl (ih mem xz zy)
      · exact Or.inr ⟨ih mem xz zk, ky⟩
      · exact Or.inr ⟨xk, ih mem kz zy⟩
      · exact Or.inr ⟨xk, ky⟩

theorem viaIffChain {rows : List Row} (allRows : ∀ a, a ∈ rows) :
    Via v S T rows x y ↔ Chain v S T x y := by
  constructor
  · clear allRows
    induction rows generalizing x y with
    | nil => exact fun e => .extend (.refl x) e
    | cons k ks ih =>
      intro h
      exact Or.elim h (fun e => ih e) (fun e => append (ih e.1) (ih e.2))
  · intro p
    induction p with
    | refl => exact direct (.inl fun _ _ => rfl)
    | extend _ edge ih => exact pivot (allRows _) ih (direct edge)

theorem finiteCriterion (v : Row → Col → Value) (S T : Col → Prop)
    [DecidableRel (Step v S T)] (rows : List Row) (allRows : ∀ a, a ∈ rows) :
    Transfer v S T ↔ Connected v S T := by
  letI := viaDec v S T rows
  refine ⟨connectedOfTransfer ?_, transferOfConnected⟩
  intro a
  exact ⟨fun b => decide (Via v S T rows a b),
    fun _ => decide_eq_true_iff.trans (viaIffChain allRows)⟩

-- The two fields are labelled false (left) and true (right).
def left (i : Bool) := i = false
def right (i : Bool) := i = true

-- Only 00 and 11 are present. Either single field determines the bit.
def diagonal (r : Bool) (_ : Bool) := r

theorem diagonalFailure :
    Sufficient diagonal left id ∧ Sufficient diagonal right id ∧
    ¬ Sufficient diagonal (Common left right) id ∧ ¬ Connected diagonal left right := by
  have s : Sufficient diagonal left id := fun _ _ e => e false rfl
  have t : Sufficient diagonal right id := fun _ _ e => e true rfl
  have notBoth : ¬ Sufficient diagonal (Common left right) id := by
    intro h
    have e := h false true (fun _ hi => False.elim (Bool.false_ne_true (hi.1.symm.trans hi.2)))
    exact Bool.false_ne_true e
  exact ⟨s, t, notBoth, fun h => notBoth (transferOfConnected h id s t)⟩

def square (r : Bool × Bool) (i : Bool) := if i then r.2 else r.1

theorem squareConnected : Connected square left right := by
  intro r s _
  let mid := (r.1, s.2)
  have a : Same square left r mid := by
    intro i h
    change i = false at h
    subst i
    rfl
  have b : Same square right mid s := by
    intro i h
    change i = true at h
    subst i
    rfl
  exact .extend (.extend (.refl r) (.inl a)) (.inr b)

theorem squareTransfer : Transfer square left right := transferOfConnected squareConnected

theorem diagonalNoTransfer : ¬ Transfer diagonal left right :=
  fun h => diagonalFailure.2.2.1 (h id diagonalFailure.1 diagonalFailure.2.1)

instance diagDec : DecidableRel (Step diagonal left right) := fun x y => by
  unfold Step Same left right
  infer_instance

def linkedDiagonal : Bool :=
  @decide (Via diagonal left right [false, true] false true)
    (viaDec diagonal left right [false, true] false true)

theorem noDiagonalPath : linkedDiagonal = false := by decide

instance squareDec : DecidableRel (Step square left right) := fun x y => by
  unfold Step Same left right
  infer_instance

def fullSquare : List (Bool × Bool) :=
  [(false, false), (false, true), (true, false), (true, true)]

def linkedSquare : Bool :=
  @decide (Via square left right fullSquare (false, false) (true, true))
    (viaDec square left right fullSquare (false, false) (true, true))

theorem squarePath : linkedSquare = true := by decide

#print axioms staysInside
#print axioms constantOnChain
#print axioms connectedOfTransfer
#print axioms criterion
#print axioms viaIffChain
#print axioms finiteCriterion
#print axioms diagonalFailure
#print axioms squareConnected
#print axioms squareTransfer
#print axioms diagonalNoTransfer
#print axioms noDiagonalPath
#print axioms squarePath

end Connectivity
