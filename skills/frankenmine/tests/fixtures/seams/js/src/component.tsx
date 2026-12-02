import React from 'react';
import styles from './component.module.css';
import logo from '../assets/logo.svg';

export default function Widget() {
  return <div className={styles.box}>Don't import 'react' twice <img src={logo} alt="" /></div>;
}
