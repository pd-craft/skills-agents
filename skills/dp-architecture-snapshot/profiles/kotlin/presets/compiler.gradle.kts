// Profile kotlin: the compiler settings of the rule card, a snippet and not a whole build file.
// Status: run on the Kotlin compiler and Gradle plugin 2.5.0.
// Adopt: copy the block into the build.gradle.kts of each module, after `plugins { }`.
// Every setting below names the rule it holds ("card": cards/kotlin.md).
kotlin {
    // Card, Boundary: in a module that others depend on, `public` is written out. Leave the line out of an application
    // module. Test sources are not checked.
    explicitApi()

    compilerOptions {
        // Card, Data and absence, a value from Java: for some null annotations in Java code (JSR-305 nicknames) the
        // compiler only warns when a value that may be null is used as if it never were. This makes it an error.
        allWarningsAsErrors.set(true)
    }
}
