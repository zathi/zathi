<picture>
  <source media="(prefers-color-scheme: light)" srcset="img/header-light.svg">
  <img src="img/header-dark.svg" width="100%" alt="zathi, always one more lap to go">
</picture>

<picture>
  <source media="(prefers-color-scheme: light)" srcset="img/status-light.svg">
  <img src="img/status-dark.svg" width="100%" alt="status of my latest repositories">
</picture>

<picture>
  <source media="(prefers-color-scheme: light)" srcset="img/activity-light.svg">
  <img src="img/activity-dark.svg" width="100%" alt="a year of contributions and the languages I write">
</picture>

<details>
<summary><sub>how this page works</sub></summary>
<br>

every image here is built on [livery](https://github.com/zathi/livery), my design system

- the ground is asphalt, matte with a little grain
- light is state: a row only lights up when a build is running or failing
- colour is a flag: blue running, red failing, green passing, no flag when idle
- nothing moves unless something is changing

an action rebuilds the images every six hours from the livery tokens, so a change in livery shows up here on its own

</details>
