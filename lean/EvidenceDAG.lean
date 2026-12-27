import Std
import EvidenceFlow

/- This finite semantic DAG abstracts n-ary Python combine as binary union.
   Repeated references (including same-ref union) are deliberately more general
   than accepted Python parser inputs. The theorem concerns declared label
   reachability only, not parser equivalence, authenticity, or runtime costs. -/

namespace Willay

inductive Node (n : Nat) where
  | input (label : Label)
  | alias (source : Fin n)
  | union (left right : Fin n)

inductive DAG : Nat → Type where
  | empty : DAG 0
  | snoc {n : Nat} (prior : DAG n) (node : Node n) : DAG (n+1)

def evalNode (values : Vector (List Label) n) : Node n → List Label
  | .input label => [label]
  | .alias source => values[source.val]
  | .union left right => (values[left.val] ++ values[right.val]).eraseDups

def compute : {n : Nat} → DAG n → Vector (List Label) n
  | _, .empty => #v[]
  | _, .snoc prior node =>
      let before := compute prior
      before.push (evalNode before node)

def reachable : {n : Nat} → DAG n → Fin n → Label → Prop
  | 0, .empty, i, _ => Fin.elim0 i
  | _+1, .snoc prior node, i, label =>
      Fin.lastCases
        (match node with
        | .input declared => declared = label
        | .alias source => reachable prior source label
        | .union left right => reachable prior left label ∨ reachable prior right label)
        (fun j => reachable prior j label) i

theorem compute_iff_reachable {n : Nat} (g : DAG n) (i : Fin n) (label : Label) :
    label ∈ (compute g)[i.val] ↔ reachable g i label := by
  induction g with
  | empty => exact Fin.elim0 i
  | @snoc n prior node ih =>
      refine Fin.lastCases ?_ ?_ i
      · cases node <;> simp [compute, reachable, evalNode, ih, eq_comm]
      · intro j
        cases node <;> simp [compute, reachable, j.isLt, ih]

theorem no_new_measured_dag {n : Nat} (g : DAG n) (i : Fin n)
    (h : ¬ reachable g i Label.measured) :
    Label.measured ∉ (compute g)[i.val] :=
  fun hm => h ((compute_iff_reachable g i Label.measured).mp hm)

theorem unavailable_retained_dag {n : Nat} (g : DAG n) (i : Fin n)
    (h : reachable g i Label.unavailable) :
    Label.unavailable ∈ (compute g)[i.val] :=
  (compute_iff_reachable g i Label.unavailable).mpr h

-- Synthetic shared-subgraph fixture; a repeated union must not duplicate labels.
def sharedFixture : DAG 5 :=
  .snoc (.snoc (.snoc (.snoc (.snoc .empty (.input .reported))
    (.input .unavailable)) (.alias ⟨0, by decide⟩))
    (.union ⟨2, by decide⟩ ⟨1, by decide⟩))
    (.union ⟨3, by decide⟩ ⟨3, by decide⟩)

example : Label.reported ∈ (compute sharedFixture)[4] := by decide
example : Label.unavailable ∈ (compute sharedFixture)[4] := by decide
example : Label.measured ∉ (compute sharedFixture)[4] := by decide
example : ((compute sharedFixture)[4]).length = 2 := by decide

#print axioms compute_iff_reachable
#print axioms no_new_measured_dag
#print axioms unavailable_retained_dag
end Willay
