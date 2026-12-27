// Profile typescript: the linter rules (ESLint and typescript-eslint) of the rule card.
// Status: rule names and options checked against docs; selectors not run (node names checked against the parser source).
// Adopt: save as eslint.config.mjs in the project root, fill the globs below, install the dev packages `eslint`,
// `typescript-eslint` and a `typescript` that typescript-eslint supports (layout.md, Language server).
// Every setting below names the rule it holds ("card": cards/typescript.md). A rule that is not listed here is off.
import { defineConfig } from 'eslint/config';
import tseslint from 'typescript-eslint';

const dirs = {
  source: ['<source glob>'], // own code without tests, e.g. src/**/*.{ts,tsx}
  api: ['<API dirs glob>'], // e.g. src/services/*/api/**/*.ts
  pure: ['<pure dirs glob>'], // e.g. src/domain/**/*.ts
  implementation: ['<implementation dirs glob>'], // e.g. src/services/*/impl/**/*.ts
  rendering: ['<rendering dirs glob>'], // e.g. src/ui/**/*.tsx; no such dir: remove this line and its block below
};
// An unfilled glob matches no file, and its rules would be off without a word.
const unfilled = Object.values(dirs).flat().filter((glob) => glob.includes('<'));
if (unfilled.length > 0) throw new Error(`eslint.config.mjs: fill ${unfilled.join(', ')}`);

// Several card rules share the one id `no-restricted-syntax`. When two blocks set it for the same file, the later list
// REPLACES the earlier one, it is not merged. So each scope below gets one complete list, built from these parts; add a
// selector to a part, never as a further block.
const everywhere = [
  // Card, Boundary: an API names each export.
  { selector: 'ExportAllDeclaration', message: 'Name each export; `export *` publishes what is added later.' },
  // Card, Data and absence: data is readonly.
  { selector: 'TSPropertySignature:not([readonly=true])', message: 'Make the property `readonly`.' },
  { selector: ':not(TSTypeOperator[operator="readonly"]) > TSArrayType', message: 'Write `readonly T[]`.' },
  { selector: 'TSTypeReference[typeName.name=/^(Array|Map|Set)$/]', message: 'Use the `Readonly…` type.' },
  // Card, Data and absence: absence is a case of a union.
  { selector: ':matches(TSNullKeyword, TSUndefinedKeyword)', message: "Absence is a case: `{ kind: 'none' }`." },
];
// Card, Data and absence: no `?` either. Left out for rendering, where a component's props may have it.
const noOptional = [
  {
    selector: ':matches(TSPropertySignature, TSMethodSignature, PropertyDefinition, Identifier)[optional=true]',
    message: "Absence is a case: `{ kind: 'none' }`.",
  },
];
// Card, Data and absence: state is plain objects.
const noClass = [{ selector: ':matches(ClassDeclaration, ClassExpression)', message: 'Use a plain readonly object.' }];
// Card, Functional core: pure code takes time and random values as parameters.
const noImpureCall = [
  ['Date', 'now'],
  ['Math', 'random'],
  ['performance', 'now'],
].map(([object, name]) => ({
  selector: `CallExpression[callee.object.name="${object}"][callee.property.name="${name}"]`,
  message: 'Take the value as a parameter.',
}));
noImpureCall.push({
  selector: 'NewExpression[callee.name="Date"][arguments.length=0]',
  message: 'Take the time as a parameter.',
});
// Card, Across blocks: user-visible text comes from a key lookup.
const textAttribute = 'JSXAttribute[name.name=/^(title|alt|placeholder|aria-label)$/]';
const noText = [
  'JSXText[value=/\\S/]',
  ':matches(JSXElement, JSXFragment) > JSXExpressionContainer > :matches(Literal[value=/\\S/], TemplateLiteral)',
  `${textAttribute} > Literal[value=/\\S/]`,
  `${textAttribute} > JSXExpressionContainer > :matches(Literal[value=/\\S/], TemplateLiteral)`,
].map((selector) => ({ selector, message: 'Look the text up by its key.' }));

const syntax = (...parts) => ({ 'no-restricted-syntax': ['error', ...parts.flat()] });

export default defineConfig(
  {
    // All TypeScript files, tests too.
    files: ['**/*.{ts,tsx,mts,cts}'],
    plugins: { '@typescript-eslint': tseslint.plugin },
    // The rules marked "typed" need type information.
    languageOptions: { parser: tseslint.parser, parserOptions: { projectService: true } },
    rules: {
      // Card, Data and absence: no non-null `!`.
      '@typescript-eslint/no-non-null-assertion': 'error',
      // Card, Data and absence: no `any`.
      '@typescript-eslint/no-explicit-any': 'error',
      // Card, Data and absence: outside data is `unknown` until it is parsed. Typed.
      '@typescript-eslint/no-unsafe-assignment': 'error',
      // Card, Data and absence: no `as` that narrows. Typed.
      '@typescript-eslint/no-unsafe-type-assertion': 'error',
      // Card, Data and absence: a switch over a union names every case and has no `default`. Typed.
      '@typescript-eslint/switch-exhaustiveness-check': ['error', { allowDefaultCaseForExhaustiveSwitch: false }],
      // Card, Failure: every promise is awaited or handed on; `void promise` is neither. Typed.
      '@typescript-eslint/no-floating-promises': ['error', { ignoreVoid: false }],
      // Card, Functional core: a function never writes to its argument.
      'no-param-reassign': ['error', { props: true }],
      // Card, Boundary: no module mock.
      'no-restricted-properties': [
        'error',
        { object: 'vi', property: 'mock', message: 'Pass a fake to the factory.' },
        { object: 'jest', property: 'mock', message: 'Pass a fake to the factory.' },
      ],
    },
  },
  {
    files: dirs.source,
    rules: {
      ...syntax(everywhere, noOptional),
      // Card, Across blocks: a constant has a name. The ignored numbers only start, step or negate.
      '@typescript-eslint/no-magic-numbers': [
        'error',
        { ignore: [-1, 0, 1], ignoreEnums: true, ignoreNumericLiteralTypes: true },
      ],
    },
  },
  {
    // Card, Functional core: these globals only in a port's implementation.
    files: dirs.source,
    ignores: dirs.implementation,
    rules: {
      'no-restricted-globals': [
        'error',
        {
          globals: ['window', 'document', 'fetch', 'process', 'setTimeout', 'setInterval', 'setImmediate'],
          checkGlobalObject: true, // also `globalThis.fetch`; needs ESLint 9.33 or later
        },
      ],
    },
  },
  { files: dirs.api, rules: syntax(everywhere, noOptional, noClass) },
  { files: dirs.pure, rules: syntax(everywhere, noOptional, noClass, noImpureCall) },
  { files: dirs.rendering, rules: syntax(everywhere, noText) },
);
