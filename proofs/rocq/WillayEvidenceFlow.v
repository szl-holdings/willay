(* Independent finite label relation, not general Rocq equality. *)
From Stdlib Require Import Lists.List.
Import ListNotations.

Module WillayEvidenceFlow.

Set Indices Matter.

Inductive label : Type :=
| LMeasured | LUnavailable | LReported | LSynthetic.

Inductive flow : Type :=
| Input : label -> flow
| Alias : flow -> flow
| Combine : flow -> flow -> flow.

Definition label_matches (declared target : label) : Prop :=
  match declared, target with
  | LMeasured, LMeasured => True
  | LUnavailable, LUnavailable => True
  | LReported, LReported => True
  | LSynthetic, LSynthetic => True
  | _, _ => False
  end.

Definition label_match_table : Prop :=
  label_matches LMeasured LMeasured /\
  ~ label_matches LMeasured LUnavailable /\
  ~ label_matches LMeasured LReported /\
  ~ label_matches LMeasured LSynthetic /\
  ~ label_matches LUnavailable LMeasured /\
  label_matches LUnavailable LUnavailable /\
  ~ label_matches LUnavailable LReported /\
  ~ label_matches LUnavailable LSynthetic /\
  ~ label_matches LReported LMeasured /\
  ~ label_matches LReported LUnavailable /\
  label_matches LReported LReported /\
  ~ label_matches LReported LSynthetic /\
  ~ label_matches LSynthetic LMeasured /\
  ~ label_matches LSynthetic LUnavailable /\
  ~ label_matches LSynthetic LReported /\
  label_matches LSynthetic LSynthetic.

Lemma label_match_table_checked : label_match_table.
Proof. unfold label_match_table; simpl; tauto. Qed.

Fixpoint leaf_member (l : label) (ls : list label) : Prop :=
  match ls with
  | [] => False
  | x :: xs => label_matches x l \/ leaf_member l xs
  end.

Lemma leaf_member_append : forall l xs ys,
  leaf_member l (xs ++ ys) <-> leaf_member l xs \/ leaf_member l ys.
Proof.
  intros l xs. induction xs as [|x xs IH]; intro ys; simpl.
  - tauto.
  - specialize (IH ys). tauto.
Qed.

Fixpoint leaves (f : flow) : list label :=
  match f with
  | Input l => [l]
  | Alias a => leaves a
  | Combine a b => leaves a ++ leaves b
  end.

Fixpoint carries (l : label) (f : flow) : Prop :=
  match f with
  | Input declared => label_matches declared l
  | Alias a => carries l a
  | Combine a b => carries l a \/ carries l b
  end.

Theorem carries_iff_leaf : forall (l : label) (f : flow),
  carries l f <-> leaf_member l (leaves f).
Proof.
  intros l f.
  induction f as [d | a IH | a IHa b IHb].
  - simpl. tauto.
  - simpl. exact IH.
  - simpl. pose proof (leaf_member_append l (leaves a) (leaves b)) as Happend.
    tauto.
Qed.

Theorem no_new_measured : forall f,
  ~ leaf_member LMeasured (leaves f) -> ~ carries LMeasured f.
Proof.
  intros f H Hcarry.
  apply H.
  apply (proj1 (carries_iff_leaf LMeasured f)).
  exact Hcarry.
Qed.

Theorem unavailable_retained : forall f,
  leaf_member LUnavailable (leaves f) -> carries LUnavailable f.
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
  ~ carries LMeasured shared_shape /\ label_match_table.
Proof.
  split.
  - unfold shared_shape; simpl; tauto.
  - split.
    + unfold shared_shape; simpl; tauto.
    + split.
      * unfold shared_shape; simpl; tauto.
      * exact label_match_table_checked.
Qed.

Set Printing All Assumptions.
Print Typing Flags.
Print Assumptions carries_iff_leaf.
Print Assumptions no_new_measured.
Print Assumptions unavailable_retained.
Print Assumptions shared_shape_declared.

End WillayEvidenceFlow.
