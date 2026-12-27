use super::{attr, with_role};
use crate::table_of_contents::{Heading, TableOfContents};
use ui::a11y::Role;
use ui::element::Element;

fn headings() -> TableOfContents {
    TableOfContents::new(
        "toc",
        &[
            Heading::new("intro", "Introduction", 1),
            Heading::new("details", "Details", 2),
            Heading::new("more", "More", 2),
            Heading::new("end", "End", 1),
        ],
    )
}

fn view(toc: &TableOfContents) -> Element {
    toc.view("Contents").unwrap()
}

#[test]
fn it_lists_the_headings_as_links() {
    let toc = headings();
    let view = view(&toc);
    let nav = with_role(&view, Role::Navigation);
    assert_eq!(nav.len(), 1);
    assert_eq!(nav[0].name, "Contents");
    let links = with_role(&view, Role::Link);
    let names: Vec<&str> = links.iter().map(|link| link.name.as_str()).collect();
    assert_eq!(names, ["Introduction", "Details", "More", "End"]);
}

#[test]
fn the_headings_are_nested_by_level() {
    let toc = headings();
    let view = view(&toc);
    let lists = with_role(&view, Role::List);
    // outer list plus one nested list under "Introduction"
    assert!(lists.len() >= 2);
}

#[test]
fn the_section_in_view_is_marked() {
    let mut toc = headings();
    toc.set_positions([0u64, 100, 200, 300]);
    toc.set_scroll(150);
    let view = view(&toc);
    let links = with_role(&view, Role::Link);
    let current: Vec<_> = links.iter().map(|link| attr(&view, &link.path, "aria-current")).collect();
    assert_eq!(current, [None, Some("true".to_string()), None, None]);
}

#[test]
fn the_last_heading_is_current_at_the_end() {
    let mut toc = headings();
    toc.set_positions([0u64, 100, 200, 300]);
    toc.set_scroll(10_000);
    let view = view(&toc);
    let links = with_role(&view, Role::Link);
    let current: Vec<_> = links.iter().map(|link| attr(&view, &link.path, "aria-current")).collect();
    assert_eq!(current, [None, None, None, Some("true".to_string())]);
}

#[test]
fn it_handles_an_empty_table() {
    let toc = TableOfContents::new("toc", &[] as &[Heading]);
    let view = toc.view("Contents").unwrap();
    let nav = with_role(&view, Role::Navigation);
    assert_eq!(nav.len(), 1);
    assert!(with_role(&view, Role::Link).is_empty());
}
