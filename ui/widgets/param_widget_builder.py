from PyQt5.QtWidgets import QSpinBox, QDoubleSpinBox, QCheckBox, QComboBox, QLineEdit, QFormLayout


class ParamWidgetBuilder:
    @staticmethod
    def build(schema: dict, parent_layout: QFormLayout, param_widgets: dict, config: dict):
        for param in schema.get('params', []):
            ptype = param.get('type')
            name = param['name']
            label = param.get('label', name)
            default = param.get('default')

            print(ptype, name, default)

            if ptype == 'int':
                widget = QSpinBox()
                widget.setRange(param.get('min', 0), param.get('max', 100))
                widget.setValue(default if default is not None else 0)
                widget.valueChanged.connect(lambda v, n=name: config.update({n: v}))
            elif ptype == 'float':
                widget = QDoubleSpinBox()
                # Устанавливаем диапазон, шаг (по умолчанию 0.1) и количество десятичных знаков
                widget.setRange(param.get('min', -1e6), param.get('max', 1e6))
                widget.setSingleStep(param.get('step', 0.1))
                widget.setDecimals(param.get('decimals', 3))
                widget.setValue(default if default is not None else 0.0)
                widget.valueChanged.connect(lambda v, n=name: config.update({n: v}))
            elif ptype == 'bool':
                widget = QCheckBox()
                widget.setChecked(bool(default))
                widget.stateChanged.connect(lambda state, n=name: config.update({n: bool(state)}))
            elif ptype == 'choice':
                widget = QComboBox()
                widget.addItems(param.get('options', []))
                if isinstance(default, int):
                    widget.setCurrentIndex(default)
                widget.currentIndexChanged.connect(lambda idx, n=name: config.update({n: idx}))
            elif ptype == 'string':
                widget = QLineEdit()
                if default:
                    widget.setText(default)
                widget.textChanged.connect(lambda text, n=name: config.update({n: text}))
            else:
                continue

            parent_layout.addRow(label, widget)
            param_widgets[name] = widget
            config[name] = default
