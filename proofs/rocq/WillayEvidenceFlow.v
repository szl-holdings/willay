(* Source-only independent abstract tree model. Target Rocq 9.x. *)
From Stdlib Require Import Lists.List.
Import ListNotations.

Module WillayEvidenceFlow.

Inductive label : Type :=
| LMeasured | LUnavailable | LReported | LSynthetic.

Inductive flow : Type :=
| Input : label -> flow
| Alias : flow -> flow
| Combine : flow -> flow -> flow.

Fixpoint leaves (f : flow) : list label :=
  match f with
  | Input l => [l]
  | Alias a => leaves a
  | Combine a b => leaves a ++ leaves b
  end.

Fixpoint carries (l : label) (f : flow) : Prop :=
  match f with
  | Input declared => declared = l
  | Alias a => carries l a
  | Combine a b => carries l a \/ carries l b
  end.

Theorem carries_iff_leaf : forall (l : label) (f : flow),
  carries l f <-> In l (leaves f).
Proof.
  intros l f.
  induction f as [d | a IH | a IHa b IHb].
  - simpl. tauto.
  - simpl. exact IH.
  - simpl. rewrite in_app_iff, <- IHa, <- IHb. tauto.
Qed.

Theorem no_new_measured : forall f,
  ~ In LMeasured (leaves f) -> ~ carries LMeasured f.
Proof.
  intros f H Hcarry.
  apply H.
  apply (proj1 (carries_iff_leaf LMeasured f)).
  exact Hcarry.
Qed.

Theorem unavailable_retained : forall f,
  In LUnavailable (leaves f) -> carries LUnavailable f.
Proof.
  intros f H.
  apply (proj2 (carries_iff_leaf LUnavailable f)).
  exact H.
Qed.

Definition shared_shape : flow :=
  Combine (Alias (Input LReported))
          (Combine (Input LReported) (Input LUnavailable)).

Example shared_shape_declared :
  carries LReported shared_shape /\
  carries LUnavailable shared_shape /\
  ~ carries LMeasured shared_shape.
Proof. unfold shared_shape; simpl; intuition congruence. Qed.

Set Printing All Assumptions.
Print Typing Flags.
Print Assumptions carries_iff_leaf.
Print Assumptions no_new_measured.
Print Assumptions unavailable_retained.
Print Assumptions shared_shape_declared.

End WillayEvidenceFlow.
