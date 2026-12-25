# Diagram sources

The capstone C1, C2 and C3 diagrams are generated from these scripts, so component names stay identical across views.
Open the `.drawio` files in [diagrams.net](https://app.diagrams.net) to edit them by hand.

```bash
python3 c1.py ../c1-context.drawio
python3 c2.py ../c2-deployment.drawio
python3 c3.py ../c3-dual-path.drawio
# PNG export (needs: npm i mxgraph playwright)
node render.js ../c1-context.drawio ../c1-context.png
```
