fn main() {
    // 1.75: the widgets' touch targets come out at 70-84 pixels on the unit's 768x1024 screen
    slint_build::compile_with_config("ui/main.slint", slint_build::CompilerConfiguration::new()
        .with_style("material".into())
        .with_scale_factor(1.75)
        .embed_resources(slint_build::EmbedResourcesKind::EmbedForSoftwareRenderer)).unwrap();
}
