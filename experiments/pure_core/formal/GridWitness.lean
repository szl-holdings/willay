namespace SZL.WillayGrid
structure Run where
  lo : Nat
  hi : Nat
  deriving DecidableEq, Repr
def count (r : Run) : Nat := r.hi + 1 - r.lo
def valid (n : Nat) (r : Run) : Prop := r.lo ≤ r.hi ∧ r.hi < n
theorem inclusive_count_bounded (n : Nat) (r : Run) (h : valid n r) :
    0 < count r ∧ count r ≤ n := by
  rcases h with ⟨hl, hh⟩
  unfold count
  omega
def dominates (a b : Run) : Prop :=
  count b ≤ count a ∧ (count a = count b → a.lo ≤ b.lo)
theorem dominates_refl (a : Run) : dominates a a := by
  exact ⟨Nat.le_refl _, fun _ => Nat.le_refl _⟩
theorem dominates_trans (a b c : Run) (hab : dominates a b) (hbc : dominates b c) : dominates a c := by
  refine ⟨Nat.le_trans hbc.1 hab.1, ?_⟩
  intro eq
  have h1 := hab.1
  have h2 := hbc.1
  have hab' : count a = count b := by omega
  have hbc' : count b = count c := by omega
  exact Nat.le_trans (hab.2 hab') (hbc.2 hbc')
def best (a b : Run) : Run :=
  if count a < count b then b
  else if count b < count a then a
  else if a.lo ≤ b.lo then a else b
theorem best_is_member (a b : Run) : best a b = a ∨ best a b = b := by
  unfold best
  split
  · exact Or.inr rfl
  · split
    · exact Or.inl rfl
    · split
      · exact Or.inl rfl
      · exact Or.inr rfl
theorem best_dominates_left (a b : Run) : dominates (best a b) a := by
  unfold best
  split
  · unfold dominates; constructor <;> omega
  · split
    · exact dominates_refl a
    · split
      · exact dominates_refl a
      · unfold dominates; constructor <;> omega
theorem best_dominates_right (a b : Run) : dominates (best a b) b := by
  unfold best
  split
  · exact dominates_refl b
  · split
    · unfold dominates; constructor <;> omega
    · split
      · unfold dominates; constructor <;> omega
      · exact dominates_refl b
def select (seed : Run) : List Run → Run
  | [] => seed
  | a :: tail => select (best seed a) tail
theorem select_dominates_seed (seed : Run) (xs : List Run) : dominates (select seed xs) seed := by
  induction xs generalizing seed with
  | nil => exact dominates_refl seed
  | cons a tail ih =>
    exact dominates_trans _ _ _ (ih (best seed a)) (best_dominates_left seed a)
theorem select_dominates_all (seed : Run) (xs : List Run) (r : Run) (hr : r ∈ xs) :
    dominates (select seed xs) r := by
  induction xs generalizing seed with
  | nil => simp at hr
  | cons a tail ih =>
    rcases List.mem_cons.mp hr with h | h
    · subst r
      exact dominates_trans _ _ _ (select_dominates_seed (best seed a) tail) (best_dominates_right seed a)
    · exact ih (best seed a) h
theorem select_is_member (seed : Run) (xs : List Run) : select seed xs ∈ seed :: xs := by
  induction xs generalizing seed with
  | nil => simp [select]
  | cons a tail ih =>
    have hm := ih (best seed a)
    rcases List.mem_cons.mp hm with h | h
    · rcases best_is_member seed a with hb | hb
      · exact List.mem_cons.mpr (Or.inl (h.trans hb))
      · exact List.mem_cons.mpr (Or.inr (List.mem_cons.mpr (Or.inl (h.trans hb))))
    · exact List.mem_cons.mpr (Or.inr (List.mem_cons.mpr (Or.inr h)))
theorem selected_valid (n : Nat) (seed : Run) (xs : List Run)
    (h : ∀ r ∈ seed :: xs, valid n r) : valid n (select seed xs) :=
  h _ (select_is_member seed xs)
theorem selected_earliest_tie (seed : Run) (xs : List Run) (r : Run)
    (hr : r ∈ seed :: xs) (hcount : count (select seed xs) = count r) :
    (select seed xs).lo ≤ r.lo := by
  rcases List.mem_cons.mp hr with h | h
  · subst r
    exact (select_dominates_seed seed xs).2 hcount
  · exact (select_dominates_all seed xs r h).2 hcount
#print axioms inclusive_count_bounded
#print axioms best_dominates_left
#print axioms best_dominates_right
#print axioms select_dominates_seed
#print axioms select_dominates_all
#print axioms select_is_member
#print axioms selected_valid
#print axioms selected_earliest_tie
#eval count ⟨98,360⟩
#eval count ⟨0,10⟩
#eval select ⟨0,2⟩ [⟨4,6⟩]
#eval select ⟨0,0⟩ [⟨3,6⟩]
end SZL.WillayGrid
