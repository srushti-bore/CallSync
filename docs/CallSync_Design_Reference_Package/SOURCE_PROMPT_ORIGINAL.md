# CallSync — Premium Minimal UI Redesign & Design System Implementation

## Mission

Redesign the existing CallSync website into a premium, minimal, modern B2B SaaS platform.

The current design feels crowded, overly generic and visually influenced by common AI-generated SaaS dashboard templates.

I want a carefully art-directed interface that feels intentionally designed by an experienced product designer.

**The objective is not to make the website more decorative. The objective is to make it more refined, spacious, functional and visually distinctive.**

Before implementation:
- Inspect the existing repository and application architecture.
- Understand the current components, routes and design system.
- Preserve existing business logic, integrations and functionality.
- Identify the elements responsible for visual clutter and unnecessary complexity.
- Reuse existing components where appropriate.
- Do not blindly replace the existing application with a generic dashboard template.

---

## 1. Core Design Direction

Design personality:

- Minimal
- Premium
- Elegant
- Calm
- Sophisticated
- Professional
- Human-designed
- Modern B2B SaaS

The design must feel intentional rather than AI-generated.

Avoid:
- Generic AI dashboard aesthetics.
- Excessive gradients.
- Unnecessary decorative elements.
- Heavy glassmorphism.
- Neon colours.
- Glowing borders.
- Oversized typography.
- Excessively rounded components.
- Random colour combinations.
- Unnecessary floating cards.
- Crowded layouts.
- Repetitive card structures.

Use a restrained visual language with strong alignment, consistent proportions and carefully selected colours.

## 2. CallSync Colour System

Use the following refined pastel palette as the primary brand identity.

| Colour | Hex | Usage |
|---|---|---|
| Warm Stone | #C8B9A8 | Soft replacement for olive |
| Soft Sand | #F3E8DE | Supporting pastel surface |
| Dusty Rose | #D8B8B2 | Secondary accent |
| Muted Plum | #79545E | Brand emphasis |
| Light Taupe | #D5C3B3 | Supporting accent |
| Warm White | #FAF8F5 | Main application background |
| White | #FFFFFF | Cards and elevated surfaces |
| Charcoal | #39343A | Primary text |

### Colour distribution

- 65–75% neutral light surfaces.
- 15–20% soft pastel surfaces.
- 5–10% brand accents.
- Remaining colour reserved for functional status indicators.

Important:
- Do not use the original dark olive green as a dominant accent.
- Do not introduce green into the branding.
- Do not apply all pastel colours to every card.
- Muted Plum should be used selectively.
- Maintain sufficient contrast for text and controls.
- Use semantic colours for success, warning and error states only when necessary.

Do not introduce additional brand colours without first documenting why they are necessary.

## 3. Light Mode

Implement a complete light-mode experience as the primary appearance.

Requirements:
- Warm off-white application background.
- Clean white cards.
- Soft pastel supporting surfaces.
- Charcoal typography.
- Restrained muted-plum primary accents.
- Fine, subtle borders.
- Very soft elevation.
- Consistent visual hierarchy.

Light mode must look complete and intentionally designed, not like a dark theme with its background simply changed to white.

Keep the design tokens structured so a proper dark mode can be introduced later without rewriting components.

## 4. Advanced Spacing & Layout Refinement

This is one of the highest-priority requirements.

The existing interface feels crowded. Improve its visual breathing room.

Use a consistent 4px spacing system.

Suggested scale:

| Token | Value |
|---|---:|
| space-1 | 4px |
| space-2 | 8px |
| space-3 | 12px |
| space-4 | 16px |
| space-5 | 20px |
| space-6 | 24px |
| space-8 | 32px |
| space-10 | 40px |
| space-12 | 48px |
| space-16 | 64px |

Layout principles:

- Increase separation between major sections.
- Give dashboard cards comfortable internal padding.
- Avoid placing unrelated information too close together.
- Establish consistent horizontal alignment.
- Improve whitespace around headings.
- Use consistent gaps between navigation items.
- Avoid unnecessary nested containers.
- Do not compress content to fit more cards into a single row.
- Keep data-dense tables readable without making them oversized.

Use approximately 24–32px for major section separation where appropriate, with 20–24px card padding for larger dashboard panels.

Apply spacing according to component importance, not blindly across every element.

## 5. Typography

Use Inter as the initial font family, unless the existing project has a better-established typography system.

Maintain a limited, consistent type scale.

- Page headings: 22–26px.
- Section headings: 16–18px.
- Card headings: 14–16px.
- Body: 14px.
- Supporting text: 12–13px.
- Small metadata: 11–12px.

Use:
- Medium weights for headings.
- Regular weights for body text.
- Semibold for important values.
- Tabular numerals for metrics.

Avoid excessive font-weight variations and unnecessary uppercase text.

## 6. Component Design

### Sidebar
- Minimal navigation.
- Clean icon and label alignment.
- Soft neutral or warm-stone surface.
- Restrained active-state treatment.
- No oversized navigation icons.
- Proper separation between navigation groups.

### Header
- Compact and elegant.
- Consistent alignment.
- Search should not dominate the layout.
- Profile and notification controls should remain subtle.

### Dashboard Cards
- Predominantly white.
- Subtle borders.
- Consistent radius.
- Comfortable internal padding.
- Consistent card heights within the same row.
- No unnecessary decorative gradients.

### Buttons
- Muted-plum primary action.
- White or warm-neutral secondary actions.
- Consistent heights and spacing.
- Proper hover, focus, disabled and loading states.

### Tables
- Clear column hierarchy.
- Comfortable row spacing.
- Thin separators.
- Properly aligned numerical values.
- Readable metadata.
- Responsive overflow handling.

### Forms
- Clear labels.
- Consistent input heights.
- Subtle outlines.
- Accessible focus states.
- Proper validation messages.

## 7. Animation & Interaction

Use GSAP as the primary animation engine.

Animations must feel refined, purposeful and lightweight.

Permitted animation patterns:
- Subtle entrance transitions.
- Carefully timed section reveals.
- Smooth card transitions.
- Small hover interactions.
- Subtle number transitions for real metrics.
- Controlled 3D floating objects in specifically chosen visual areas.

### 3D Floating Objects

Use 3D elements only where they strengthen the brand experience.

Rules:
- Keep objects minimal.
- Use soft material finishes.
- Use the CallSync pastel palette.
- Avoid excessive floating objects.
- Do not cover important content.
- Avoid distracting continuous movement.
- Do not turn every dashboard section into a 3D scene.

Use 3D elements sparingly, preferably in the marketing hero or designated visual sections rather than operational dashboard screens.

### Smooth Scrolling

Use Lenis for smooth scrolling.

Requirements:
- Preserve native-feeling scrolling.
- Avoid excessive inertia.
- Ensure compatibility with GSAP.
- Clean up animation and scroll instances properly.
- Respect reduced-motion preferences.
- Do not interfere with nested scrollable containers or mobile interactions.

Use GSAP and Lenis together only with a properly configured integration.

## 8. Minimal Motion Philosophy

The animation should be almost invisible when the user is focused on work.

Avoid:
- Constantly moving backgrounds.
- Excessive parallax.
- Aggressive scroll animations.
- Repetitive floating elements.
- Long transitions.
- Unnecessary loading animations.

Prioritize usability and performance over visual effects.

## 9. Responsive Design

The redesign must work across:

- Desktop.
- Laptop.
- Tablet.
- Mobile web.

Requirements:
- Responsive navigation.
- Proper card reflow.
- Consistent spacing at different breakpoints.
- No horizontal overflow.
- Touch-friendly mobile controls.
- Readable typography.
- Appropriate mobile-specific layouts.

Do not simply shrink the desktop interface.

## 10. Accessibility & Performance

Implement:
- Keyboard navigation.
- Visible focus indicators.
- Appropriate colour contrast.
- Accessible icon labels.
- Loading states.
- Empty states.
- Error states.
- Reduced-motion support.

Performance requirements:
- Avoid unnecessary animation libraries beyond the approved stack.
- Lazy-load non-critical visual assets.
- Avoid unnecessarily heavy 3D assets.
- Prevent layout shifts.
- Avoid unnecessary re-renders.
- Maintain smooth scrolling and interactions.

## 11. Technical Implementation Rules

Before modifying code:

1. Inspect the existing project structure.
2. Read AGENTS.md and relevant project documentation.
3. Identify the existing styling framework and component library.
4. Inspect existing routes and reusable components.
5. Understand the current backend integration.
6. Identify all affected screens.

Implementation:

- Establish reusable design tokens.
- Centralize colour, typography, spacing, border and radius values.
- Build consistent reusable components.
- Preserve existing APIs and application functionality.
- Preserve authentication and authorization.
- Preserve tenant isolation.
- Do not introduce fake data.
- Do not remove existing features.
- Do not modify unrelated backend logic.
- Do not introduce unnecessary dependencies.
- Use the existing project conventions wherever possible.

## 12. Visual Quality Assurance

After implementation:

- Capture screenshots of the redesigned screens.
- Compare the visual hierarchy before and after.
- Check spacing and padding.
- Check typography consistency.
- Check the colour balance.
- Check responsiveness.
- Check animation smoothness.
- Check light-mode consistency.
- Check accessibility and reduced-motion behaviour.

Fix any remaining visual clutter.

## 13. Final Acceptance Criteria

The redesign is complete only when:

- The website no longer looks like a generic AI-generated template.
- The original green-heavy appearance is removed.
- The CallSync pastel identity is consistent.
- Light mode looks polished and complete.
- Spacing is comfortable and deliberate.
- Cards and sections no longer feel crowded.
- Typography is consistent.
- Animations are subtle and purposeful.
- GSAP and Lenis work correctly together.
- 3D elements are restrained.
- Existing application functionality remains intact.
- All major screens feel like parts of one coherent product.

**Final instruction: Think like a senior product designer, not a template generator. Make fewer but better visual decisions. Prioritize clarity, proportion, whitespace, usability and brand identity. Do not add visual elements simply to make the interface look more impressive.**