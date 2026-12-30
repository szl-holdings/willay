import Puriq.Formulas.ProvedFormulas
open Puriq.Formula.Proved

namespace SZL.WillayReview

inductive CheckStatus where
  | holds | violated | noData | unavailable | keyRotated
  deriving DecidableEq, Repr

structure Audit where
  status : CheckStatus
  count : Nat
  checked : Nat
  violations : Nat
  anchorBound : Bool
  deriving Repr

def eligible (a : Audit) : Prop :=
  a.status = .holds ∧ 0 < a.count ∧ a.checked = a.count ∧
  a.violations = 0 ∧ a.anchorBound = true

def eligibleB (a : Audit) : Bool :=
  decide (a.status = .holds ∧ 0 < a.count ∧ a.checked = a.count ∧
    a.violations = 0 ∧ a.anchorBound = true)

theorem eligible_spec (a : Audit) : eligibleB a = true ↔ eligible a := by
  simp [eligibleB, eligible]

theorem partial_rejected (a : Audit) (h : a.checked < a.count) :
    eligibleB a = false := by
  simp [eligibleB, Nat.ne_of_lt h]

theorem no_data_rejected (a : Audit) (h : a.count = 0) :
    eligibleB a = false := by
  simp [eligibleB, h]

theorem indeterminate_rejected (a : Audit) (h : a.status ≠ .holds) :
    eligibleB a = false := by
  simp [eligibleB, h]

theorem unbound_rejected (a : Audit) (h : a.anchorBound = false) :
    eligibleB a = false := by
  simp [eligibleB, h]

structure State where
  next : Nat
  seqs : List Nat
  edges : KhipuEdges

def stateInv (s : State) : Prop :=
  s.seqs = f22_seqLog s.next ∧ KhipuBackwardInvariant s.edges

def newEdges (k : Nat) (deps : List Nat) : KhipuEdges :=
  deps.map (fun d => (k, d))

def append (s : State) (deps : List Nat) : State :=
  { next := s.next + 1
    seqs := s.seqs ++ [s.next]
    edges := s.edges ++ newEdges s.next deps }

theorem new_edges_backward (k : Nat) (deps : List Nat)
    (h : ∀ d ∈ deps, d < k) :
    ∀ e ∈ newEdges k deps, e.1 = k ∧ e.2 < k := by
  intro e he
  rcases List.mem_map.mp he with ⟨d, hd, heq⟩
  subst e
  exact ⟨rfl, h d hd⟩

theorem append_preserves (s : State) (deps : List Nat)
    (h : stateInv s) (hd : ∀ d ∈ deps, d < s.next) :
    stateInv (append s deps) := by
  constructor
  · change s.seqs ++ [s.next] = f22_seqLog (s.next + 1)
    rw [h.1, f22_emit_appends_length]
  · exact f4_khipu_append_preserves_invariant s.edges h.2 s.next
      (newEdges s.next deps) (new_edges_backward s.next deps hd)

theorem appended_acyclic (s : State) (deps : List Nat)
    (h : stateInv s) (hd : ∀ d ∈ deps, d < s.next) :
    ∀ a, ¬ KhipuReach (append s deps).edges a a :=
  f4_khipu_no_cycle (append s deps).edges (append_preserves s deps h hd).2

theorem appended_sequence_is_range (s : State) (deps : List Nat)
    (h : stateInv s) (hd : ∀ d ∈ deps, d < s.next) :
    (append s deps).seqs = f22_seqLog (s.next + 1) :=
  (append_preserves s deps h hd).1

theorem appended_positions_increase (s : State) (deps : List Nat)
    (h : stateInv s) (hd : ∀ d ∈ deps, d < s.next)
    (i j : Nat) (hij : i < j) (hj : j < s.next + 1) :
    ∃ a b : Nat, (append s deps).seqs[i]? = some a ∧
      (append s deps).seqs[j]? = some b ∧ a < b := by
  have hseq := appended_sequence_is_range s deps h hd
  refine ⟨i, j, ?_, ?_, hij⟩
  · rw [hseq]
    simp [f22_seqLog, Nat.lt_trans hij hj]
  · rw [hseq]
    simp [f22_seqLog, hj]

#print axioms eligible_spec
#print axioms partial_rejected
#print axioms no_data_rejected
#print axioms indeterminate_rejected
#print axioms unbound_rejected
#print axioms append_preserves
#print axioms appended_acyclic
#print axioms appended_sequence_is_range
#print axioms appended_positions_increase
#eval eligibleB ⟨.holds, 3, 3, 0, true⟩
#eval eligibleB ⟨.holds, 3, 2, 0, true⟩
#eval eligibleB ⟨.unavailable, 3, 3, 0, true⟩
#eval eligibleB ⟨.holds, 3, 3, 0, false⟩
end SZL.WillayReview
