//! Workspace adapter for the app-independent asciidoc-typst writer.

#[path = "../../../tools/asciidoc-typst/rust/src/publication.rs"]
mod publication;
#[path = "../../../tools/asciidoc-typst/rust/src/safe_document.rs"]
mod safe_document;
#[path = "../../../tools/asciidoc-typst/rust/src/typst_font.rs"]
mod typst_font;
#[path = "../../../tools/asciidoc-typst/rust/src/typst_writer.rs"]
mod typst_writer;

use crate::publication::BibliographyEntry;
use crate::safe_document::SafeDocument;
use crate::typst_font::FontRole;
use crate::typst_writer::{write_document, Cover, PublicationStyle, WriteOptions};
use serde::Deserialize;
use std::collections::HashSet;
use std::env;
use std::fs;
use std::io::{self, Read};
use std::path::PathBuf;
use std::process::ExitCode;

#[derive(Debug, Default, Deserialize)]
#[serde(rename_all = "camelCase")]
struct CliCover {
    #[serde(default)] title: String,
    #[serde(default)] subtitle: String,
    #[serde(default)] author: String,
    #[serde(default)] translator: String,
    #[serde(default)] publisher: String,
    #[serde(default)] front_image_path: String,
    #[serde(default)] back_image_path: String,
}

fn default_true() -> bool { true }
fn default_toc_depth() -> u8 { 2 }
fn default_font_size() -> f64 { 10.25 }
fn default_line_height() -> f64 { 1.58 }
fn default_paragraph_spacing() -> f64 { 0.52 }
fn default_page_width() -> String { "170mm".into() }
fn default_page_height() -> String { "240mm".into() }
fn default_margin_top() -> String { "18mm".into() }
fn default_margin_inside() -> String { "22mm".into() }
fn default_margin_outside() -> String { "16mm".into() }
fn default_margin_bottom() -> String { "22mm".into() }

#[derive(Debug, Deserialize)]
#[serde(rename_all = "camelCase")]
struct CliPublication {
    #[serde(default = "default_toc_depth")] toc_depth: u8,
    #[serde(default = "default_font_size")] base_font_size_pt: f64,
    #[serde(default = "default_line_height")] line_height: f64,
    #[serde(default = "default_paragraph_spacing")] paragraph_spacing_em: f64,
    #[serde(default = "default_true")] facing_pages: bool,
    #[serde(default = "default_true")] chapter_starts_on_new_page: bool,
    #[serde(default)] list_of_figures: bool,
    #[serde(default)] list_of_tables: bool,
    #[serde(default = "default_page_width")] page_width: String,
    #[serde(default = "default_page_height")] page_height: String,
    #[serde(default = "default_margin_top")] margin_top: String,
    #[serde(default = "default_margin_inside")] margin_inside: String,
    #[serde(default = "default_margin_outside")] margin_outside: String,
    #[serde(default = "default_margin_bottom")] margin_bottom: String,
}

impl Default for CliPublication {
    fn default() -> Self {
        serde_json::from_str("{}").expect("default publication options")
    }
}

#[derive(Debug, Deserialize)]
#[serde(rename_all = "camelCase")]
struct CliRequest {
    document: SafeDocument,
    #[serde(default)] bibliography: Vec<BibliographyEntry>,
    #[serde(default)] assets: Vec<String>,
    #[serde(default)] cover: CliCover,
    #[serde(default)] publication: CliPublication,
    #[serde(default)] template_id: String,
}

fn parse_args() -> Result<(Option<PathBuf>, PathBuf), String> {
    let mut args = env::args().skip(1);
    let mut input = None;
    let mut typst_out = None;
    while let Some(arg) = args.next() {
        match arg.as_str() {
            "--input" | "-i" => input = Some(PathBuf::from(args.next().ok_or("Missing --input value")?)),
            "--typst-out" | "-t" => typst_out = Some(PathBuf::from(args.next().ok_or("Missing --typst-out value")?)),
            "--help" | "-h" => return Err("Usage: workspace-asciidoc-typst-cli [--input request.json] --typst-out book.typ".into()),
            other => return Err(format!("Unknown argument: {other}")),
        }
    }
    Ok((input, typst_out.ok_or("Required: --typst-out <file.typ>")?))
}

fn main() -> ExitCode {
    let (input_path, typst_out) = match parse_args() {
        Ok(value) => value,
        Err(message) => { eprintln!("{message}"); return ExitCode::from(2); }
    };
    let raw = match input_path {
        Some(path) => fs::read_to_string(path),
        None => { let mut value = String::new(); io::stdin().read_to_string(&mut value).map(|_| value) }
    };
    let raw = match raw {
        Ok(value) => value,
        Err(error) => { eprintln!("Failed to read request: {error}"); return ExitCode::from(1); }
    };
    let request: CliRequest = match serde_json::from_str(&raw) {
        Ok(value) => value,
        Err(error) => { eprintln!("Invalid request: {error}"); return ExitCode::from(1); }
    };
    let is_ko = request.document.metadata.language.to_ascii_lowercase().starts_with("ko");
    let publication = &request.publication;
    let options = WriteOptions {
        style: PublicationStyle::from_template_id(&request.template_id),
        body_font: FontRole::Serif,
        heading_font: FontRole::Sans,
        base_font_size_pt: publication.base_font_size_pt,
        line_height: publication.line_height,
        letter_spacing_em: -0.01,
        word_spacing_em: 0.0,
        paragraph_spacing_em: publication.paragraph_spacing_em,
        first_line_indent_em: 0.0,
        heading_numbering: true,
        body_justification: true,
        chapter_starts_on_new_page: publication.chapter_starts_on_new_page,
        facing_pages: publication.facing_pages,
        list_of_figures: publication.list_of_figures,
        list_of_tables: publication.list_of_tables,
        accent_color: Some("#243B5A"),
        page_width: &publication.page_width,
        page_height: &publication.page_height,
        margin_top: &publication.margin_top,
        margin_right: &publication.margin_outside,
        margin_bottom: &publication.margin_bottom,
        margin_left: &publication.margin_inside,
        toc_depth: publication.toc_depth,
        figure_caption: if is_ko { "그림" } else { "Figure" },
        table_caption: if is_ko { "표" } else { "Table" },
        example_caption: if is_ko { "예제" } else { "Example" },
    };
    let cover = Cover {
        title: if request.cover.title.is_empty() { &request.document.metadata.title } else { &request.cover.title },
        subtitle: &request.cover.subtitle,
        author: if request.cover.author.is_empty() { &request.document.metadata.author } else { &request.cover.author },
        translator: &request.cover.translator,
        publisher: &request.cover.publisher,
        front_image_path: &request.cover.front_image_path,
        back_image_path: &request.cover.back_image_path,
    };
    let assets: HashSet<String> = request.assets.into_iter().collect();
    let source = match write_document(&request.document, &options, &assets, &cover, &request.bibliography) {
        Ok(value) => value,
        Err(error) => { eprintln!("Typst writer failed: {error:?}"); return ExitCode::from(1); }
    };
    match fs::write(&typst_out, source) {
        Ok(()) => ExitCode::SUCCESS,
        Err(error) => { eprintln!("Failed to write {}: {error}", typst_out.display()); ExitCode::from(1) }
    }
}
