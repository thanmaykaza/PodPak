# CSS Layout: Flexbox and Grid

Flexbox and Grid are the two modern CSS layout systems. Flexbox is one-dimensional, laying items out in a row or a column, while Grid is two-dimensional, controlling rows and columns at the same time.

## Flexbox

Setting display: flex on a container makes its children flex items. The flex-direction property chooses the main axis, either row or column. The justify-content property aligns items along the main axis, with values such as flex-start, center and space-between. The align-items property aligns items along the cross axis. The shorthand flex: 1 tells an item to grow and fill the available space equally with its siblings. The gap property sets spacing between items without margins.

## Grid

Setting display: grid creates a grid container. The grid-template-columns property defines column tracks, for example grid-template-columns: repeat(3, 1fr) creates three equal columns. The fr unit represents a fraction of the free space. The pattern repeat(auto-fill, minmax(200px, 1fr)) creates as many columns as fit, each at least 200 pixels wide, which produces a responsive layout without media queries. Named areas defined with grid-template-areas let you place items by name, such as header, sidebar and main.

## Choosing between them

Use Flexbox for components such as navigation bars, toolbars and centering a single element. Use Grid for page-level layouts and card galleries where items must line up in both directions. The two are often combined: a Grid page layout whose cells contain Flexbox components.

## Centering

The simplest way to center an element both horizontally and vertically is a container with display: grid and place-items: center.
