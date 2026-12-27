namespace Willay
inductive Label where
  | measured | unavailable | reported | synthetic
  deriving DecidableEq

inductive Flow where
  | input (label : Label)
  | alias (source : Flow)
  | combine (left right : Flow)

def leaves : Flow → List Label
  | .input l => [l]
  | .alias f => leaves f
  | .combine a b => leaves a ++ leaves b

def carries (label : Label) : Flow → Prop
  | .input l => l = label
  | .alias f => carries label f
  | .combine a b => carries label a ∨ carries label b

theorem carries_iff_leaf (label : Label) (flow : Flow) :
    carries label flow ↔ label ∈ leaves flow := by
  induction flow with
  | input l => simp [carries, leaves, eq_comm]
  | alias f ih => simpa [carries, leaves] using ih
  | combine a b iha ihb => simp [carries, leaves, iha, ihb]

theorem no_new_measured (flow : Flow)
    (h : Label.measured ∉ leaves flow) :
    ¬ carries Label.measured flow := by
  intro hc
  exact h ((carries_iff_leaf Label.measured flow).mp hc)

theorem unavailable_retained (flow : Flow)
    (h : Label.unavailable ∈ leaves flow) :
    carries Label.unavailable flow :=
  (carries_iff_leaf Label.unavailable flow).mpr h

#print axioms carries_iff_leaf
#print axioms no_new_measured
#print axioms unavailable_retained
end Willay
