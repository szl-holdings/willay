theory WillayEvidenceFlow
  imports Main
begin

datatype label = LMeasured | LUnavailable | LReported | LSynthetic

datatype flow = Input label | Alias flow | Combine flow flow

fun leaves :: "flow \<Rightarrow> label list" where
  "leaves (Input d) = [d]"
| "leaves (Alias a) = leaves a"
| "leaves (Combine a b) = leaves a @ leaves b"

fun carries :: "label \<Rightarrow> flow \<Rightarrow> bool" where
  "carries l (Input d) = (d = l)"
| "carries l (Alias a) = carries l a"
| "carries l (Combine a b) = (carries l a \<or> carries l b)"

theorem carries_iff_leaf:
  "carries l f \<longleftrightarrow> l \<in> set (leaves f)"
  by (induction f) auto

theorem no_new_measured:
  "LMeasured \<notin> set (leaves f) \<Longrightarrow> \<not> carries LMeasured f"
  by (simp add: carries_iff_leaf)

theorem unavailable_retained:
  "LUnavailable \<in> set (leaves f) \<Longrightarrow> carries LUnavailable f"
  by (simp add: carries_iff_leaf)

definition shared_shape :: flow where
  "shared_shape = Combine (Alias (Input LReported))
                         (Combine (Input LReported) (Input LUnavailable))"

lemma shared_shape_declared:
  "carries LReported shared_shape \<and> carries LUnavailable shared_shape
    \<and> \<not> carries LMeasured shared_shape"
  by (simp add: shared_shape_def)

end
