import Mathlib.Data.Finset.Lattice.Basic

/- Qualification candidate for the existing Quartet Lean/mathlib 4.35.0 plane.
   Finite-set algebra, not a checked refinement of EvidenceDAG.lean. -/

namespace WillayMathlib

inductive Label where
  | measured | unavailable | reported | synthetic
  deriving DecidableEq

def join (a b : Finset Label) : Finset Label := a ∪ b

theorem mem_join (a b : Finset Label) (l : Label) :
    l ∈ join a b ↔ l ∈ a ∨ l ∈ b := by
  simp [join]

theorem no_new_measured (a b : Finset Label)
    (ha : Label.measured ∉ a) (hb : Label.measured ∉ b) :
    Label.measured ∉ join a b := by
  simp [join, ha, hb]

theorem unavailable_retained (a b : Finset Label)
    (h : Label.unavailable ∈ a ∨ Label.unavailable ∈ b) :
    Label.unavailable ∈ join a b :=
  (mem_join a b Label.unavailable).mpr h

#print axioms mem_join
#print axioms no_new_measured
#print axioms unavailable_retained

end WillayMathlib
