//! Independent finite label-set algebra; no I/O, execution, or proof claim.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Label { Measured, Unavailable, Reported, Synthetic }

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Labels(u8);
impl Labels {
    pub fn input(label: Label) -> Self {
        let bit = match label {
            Label::Measured => 1,
            Label::Unavailable => 2,
            Label::Reported => 4,
            Label::Synthetic => 8,
        };
        Self(bit)
    }
    pub fn combine(self, other: Self) -> Self { Self(self.0 | other.0) }
    pub fn contains(self, label: Label) -> bool {
        self.0 & Self::input(label).0 != 0
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    const ALL: [Label; 4] = [Label::Measured, Label::Unavailable, Label::Reported, Label::Synthetic];
    #[test]
    fn all_pairs_match_membership() {
        for a in ALL {
            for b in ALL {
                let combined = Labels::input(a).combine(Labels::input(b));
                for l in ALL { assert_eq!(combined.contains(l), l == a || l == b); }
            }
        }
    }
    #[test]
    fn all_triples_join_properties() {
        for a in ALL {
            for b in ALL {
                for c in ALL {
                    let x = Labels::input(a); let y = Labels::input(b); let z = Labels::input(c);
                    assert_eq!(x.combine(y).combine(z), x.combine(y.combine(z)));
                    assert_eq!(x.combine(y), y.combine(x));
                    assert_eq!(x.combine(x), x);
                }
            }
        }
    }
}

#[cfg(not(test))]
fn main() {
    let all = [Label::Measured, Label::Unavailable, Label::Reported, Label::Synthetic];
    for (i, a) in all.iter().enumerate() {
        for (j, b) in all.iter().enumerate() {
            println!("{i},{j},{}", Labels::input(*a).combine(Labels::input(*b)).0);
        }
    }
}
