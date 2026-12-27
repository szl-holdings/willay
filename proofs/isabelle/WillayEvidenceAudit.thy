theory WillayEvidenceAudit
  imports WillayEvidenceFlow
begin

thm carries_iff_leaf no_new_measured unavailable_retained shared_shape_declared
thm_oracles carries_iff_leaf no_new_measured unavailable_retained shared_shape_declared
thm_deps carries_iff_leaf no_new_measured unavailable_retained shared_shape_declared

ML \<open>
  val willay_facts = @{thms carries_iff_leaf no_new_measured
                            unavailable_retained shared_shape_declared};
  val _ =
    if null (Thm_Deps.all_oracles willay_facts)
    then writeln "WILLAY_ISABELLE_ORACLES_EMPTY"
    else error "Unexpected oracle dependency in Willay proof";
\<close>

end
